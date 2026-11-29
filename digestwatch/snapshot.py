"""Resolve an image reference into a Snapshot: digests, layers, config and signature facts (read-only)."""
import json
import re
import shutil
import subprocess
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional

from .refs import ImageRef, parse_ref, tag_kind, version_key
from .registry import Client, INDEX_TYPES, RegistryError, cosign_sig_tag, referrers

SECRET_NAME = re.compile(r"(?i)(token|secret|passw|pwd|apikey|api_key|credential|private)")
SECRET_ASSIGN = re.compile(r"(?i)((?:token|secret|passw\w*|api_?key|credential)\w*=)\S+")


def redact(cmd: str, limit: int = 140) -> str:
    cmd = re.sub(r"\s+", " ", cmd.replace("/bin/sh -c #(nop)", "").replace("/bin/sh -c", "RUN")).strip()
    cmd = SECRET_ASSIGN.sub(r"\1<redacted>", cmd)
    return cmd if len(cmd) <= limit else cmd[:limit - 1] + "…"


@dataclass
class PlatformInfo:
    manifest_digest: str
    layers: List[str] = field(default_factory=list)
    entrypoint: List[str] = field(default_factory=list)
    cmd: List[str] = field(default_factory=list)
    user: str = ""
    env_names: List[str] = field(default_factory=list)
    env_hashes: Dict[str, str] = field(default_factory=dict)   # name -> short hash of value (values never stored)
    history: List[str] = field(default_factory=list)           # redacted build commands, one per layer-producing step


@dataclass
class Signature:
    checked_by: str = "http"            # "http" (presence only) or "cosign" (verified)
    present: bool = False
    verified: Optional[bool] = None     # only set when cosign ran
    object_digest: str = ""             # digest of the signature manifest, to spot re-signing
    attestation_present: bool = False
    signer: str = ""                    # key fingerprint label, or certificate identity (cosign only)
    detail: str = ""


@dataclass
class Snapshot:
    name: str
    digest: str
    media_type: str
    platforms: Dict[str, PlatformInfo] = field(default_factory=dict)
    signature: Signature = field(default_factory=Signature)
    taken_at: str = ""
    expected_signer: Dict[str, str] = field(default_factory=dict)  # opts used to verify (key path / identity)

    def to_dict(self):
        return asdict(self)

    @staticmethod
    def from_dict(d):
        s = Snapshot(d["name"], d["digest"], d.get("media_type", ""))
        s.platforms = {k: PlatformInfo(**v) for k, v in d.get("platforms", {}).items()}
        s.signature = Signature(**d.get("signature", {}))
        s.taken_at = d.get("taken_at", "")
        s.expected_signer = d.get("expected_signer", {})
        return s


def _short_hash(v: str) -> str:
    import hashlib
    return hashlib.sha256(v.encode()).hexdigest()[:12]


def _platform_info(client: Client, ref: ImageRef, mdigest: str, manifest: dict) -> PlatformInfo:
    p = PlatformInfo(manifest_digest=mdigest, layers=[l["digest"] for l in manifest.get("layers", [])])
    cfg_desc = manifest.get("config", {})
    if cfg_desc.get("digest"):
        cfg = client.blob_json(ref, cfg_desc["digest"])
        c = cfg.get("config") or {}
        p.entrypoint = c.get("Entrypoint") or []
        p.cmd = c.get("Cmd") or []
        p.user = c.get("User") or ""
        for e in c.get("Env") or []:
            k, _, v = e.partition("=")
            p.env_names.append(k)
            p.env_hashes[k] = _short_hash(v)
        p.history = [redact(h.get("created_by", "")) for h in cfg.get("history", []) if not h.get("empty_layer")]
    return p


def cosign_path() -> Optional[str]:
    return shutil.which("cosign")


def check_signature(client: Client, ref: ImageRef, digest: str, opts: Dict[str, str],
                    use_cosign: bool = True) -> Signature:
    sig = Signature()
    tag_digest = client.head_digest(ref, cosign_sig_tag(digest))
    if tag_digest:
        sig.present, sig.object_digest = True, tag_digest
    att = client.head_digest(ref, digest.replace(":", "-") + ".att")
    sig.attestation_present = bool(att)
    for r in referrers(client, ref, digest):
        at = r.get("artifactType", "")
        if "sigstore" in at or "cosign" in at or "notary" in at:
            sig.present = True
            sig.object_digest = sig.object_digest or r.get("digest", "")
            if "attest" in at or "in-toto" in at:
                sig.attestation_present = True
    has_policy = opts.get("key") or (opts.get("identity") and opts.get("issuer"))
    cs = cosign_path() if use_cosign else None
    if cs and has_policy:
        sig.checked_by = "cosign"
        cmd = [cs, "verify", "--output", "json"]
        if opts.get("key"):
            cmd += ["--key", opts["key"]]
            if opts.get("tlog") == "skip":  # key signed without a transparency-log entry (local or air-gapped)
                cmd += ["--insecure-ignore-tlog=true"]
            sig.signer = "key:" + _key_fingerprint(opts["key"])
        else:
            cmd += ["--certificate-identity", opts["identity"], "--certificate-oidc-issuer", opts["issuer"]]
            sig.signer = f"{opts['identity']} via {opts['issuer']}"
        if ref.insecure_http():
            cmd += ["--allow-insecure-registry"]
        cmd.append(f"{ref.registry}/{ref.repo}@{digest}")
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            sig.verified = r.returncode == 0
            if sig.verified:
                sig.present = True
            else:
                sig.detail = (r.stderr.strip().splitlines() or ["cosign verify failed"])[-1][:200]
        except (OSError, subprocess.TimeoutExpired) as e:
            sig.checked_by, sig.detail = "http", f"cosign could not run: {e}"
    return sig


def _key_fingerprint(path: str) -> str:
    import hashlib
    try:
        return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]
    except OSError:
        return "unreadable"


def take_snapshot(client: Client, ref_str: str, opts: Optional[Dict[str, str]] = None,
                  use_cosign: bool = True, now: str = "") -> Snapshot:
    opts = opts or {}
    ref = parse_ref(ref_str)
    digest, mt, m = client.manifest(ref, ref.tag or ref.digest)
    snap = Snapshot(ref.name, digest, mt, taken_at=now, expected_signer=dict(opts))
    if mt in INDEX_TYPES:
        for desc in m.get("manifests", []):
            pl = desc.get("platform", {})
            key = f"{pl.get('os', '?')}/{pl.get('architecture', '?')}" + (f"/{pl['variant']}" if pl.get("variant") else "")
            if key.startswith("unknown/"):  # attestation manifests inside buildx indexes
                continue
            _, _, pm = client.manifest(ref, desc["digest"])
            snap.platforms[key] = _platform_info(client, ref, desc["digest"], pm)
    else:
        snap.platforms["single"] = _platform_info(client, ref, digest, m)
    snap.signature = check_signature(client, ref, digest, opts, use_cosign)
    return snap


def release_context(client: Client, ref_str: str, new_digest: str, limit: int = 25) -> Dict[str, object]:
    """Which other tags in the repo already point at this digest? A real release is usually also published
    under a version tag. Checks at most `limit` of the newest-looking version tags with HEAD requests."""
    ref = parse_ref(ref_str)
    tags = client.tags(ref)
    versions = sorted((t for t in tags if version_key(t)), key=version_key, reverse=True)[:limit]
    same = [t for t in versions if t != ref.tag and client.head_digest(ref, t) == new_digest]
    return {"tags_seen": len(tags), "version_tags_checked": len(versions), "matching_tags": same}
