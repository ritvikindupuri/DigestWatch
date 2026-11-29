"""Cluster drift: compare what pods actually run against what the baseline or a pipeline allowlist says was built."""
import json
import re
import subprocess
from typing import Dict, List, Optional, Set

from .models import Finding
from .refs import parse_ref
from .snapshot import Snapshot

DIGEST = re.compile(r"sha256:[0-9a-f]{64}")


def allowed_from_baseline(baseline: Dict[str, dict]) -> Dict[str, Set[str]]:
    out: Dict[str, Set[str]] = {}
    for name, entry in baseline.items():
        snap = Snapshot.from_dict(entry)
        base = parse_ref(name).base
        s = out.setdefault(base, set())
        s.add(snap.digest)
        s.update(p.manifest_digest for p in snap.platforms.values())
    return out


def load_allowlist(text: str) -> Dict[str, Set[str]]:
    """A pipeline allowlist: JSON {"images": {"repo": ["sha256:..."]}} or lines of `repo@sha256:...`."""
    out: Dict[str, Set[str]] = {}
    text = text.strip()
    if text.startswith("{"):
        for repo, digests in json.loads(text).get("images", {}).items():
            out.setdefault(parse_ref(repo).base, set()).update(digests)
        return out
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if "@" in line:
            repo, d = line.split("@", 1)
            out.setdefault(parse_ref(repo).base, set()).add(d)
    return out


def kubectl_pods(context: Optional[str] = None, namespace: Optional[str] = None) -> dict:
    cmd = ["kubectl", "get", "pods", "-o", "json"]
    cmd += ["-n", namespace] if namespace else ["-A"]
    if context:
        cmd = cmd[:1] + ["--context", context] + cmd[1:]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError("kubectl failed: " + (r.stderr.strip().splitlines() or ["unknown error"])[-1])
    return json.loads(r.stdout)


def _strip_scheme(image_id: str) -> str:
    return re.sub(r"^(docker-pullable|docker|containerd)://", "", image_id)


def check_pods(pods: dict, allowed: Dict[str, Set[str]], report_untracked: bool = False):
    findings: List[Finding] = []
    seen = ok = skipped = 0
    for pod in pods.get("items", []):
        meta, st = pod.get("metadata", {}), pod.get("status", {})
        where = f"{meta.get('namespace', '?')}/{meta.get('name', '?')}"
        for cs in (st.get("initContainerStatuses") or []) + (st.get("containerStatuses") or []):
            seen += 1
            image, image_id = cs.get("image", ""), _strip_scheme(cs.get("imageID", ""))
            if "@" not in image_id:
                skipped += 1
                findings.append(Finding(
                    "UNVERIFIABLE", image, "LOW", "SUSPECTED",
                    f"{where} container '{cs.get('name')}': the node reports no registry digest for {image}.",
                    "Some runtimes only report a local image id. Without a registry digest the running image cannot be "
                    "compared to what was built.", [f"imageID: {cs.get('imageID', '(empty)')}"], where=where))
                continue
            repo, digest = image_id.split("@", 1)
            base = parse_ref(repo).base
            if base not in allowed:
                if report_untracked:
                    findings.append(Finding("UNTRACKED_IMAGE", image, "LOW", "SUSPECTED",
                                            f"{where} runs {image}, which is not in the baseline or allowlist.",
                                            "An image nobody is watching can be swapped without anyone noticing.",
                                            [f"running digest: {digest}"], where=where))
                else:
                    skipped += 1
                continue
            if digest in allowed[base]:
                ok += 1
                continue
            findings.append(Finding(
                "RUNNING_NE_BUILT", image, "HIGH", "CONFIRMED",
                f"{where} container '{cs.get('name')}' runs an image that is not the one you built or baselined.",
                "The node pulled a digest your pipeline never produced. The tag may have been swapped, or someone "
                "deployed from outside your pipeline.",
                [f"running digest:  {digest}", "allowed digests: " + ", ".join(sorted(d[:19] for d in allowed[base]))],
                fix="pin", where=where))
    return findings, {"containers_seen": seen, "matching": ok, "skipped": skipped}
