"""Compare fresh snapshots against a baseline and produce findings."""
from typing import Dict, List, Optional

from .models import Finding
from .refs import tag_kind
from .snapshot import Snapshot, release_context, take_snapshot
from .registry import Client

SHORT = lambda d: d.replace("sha256:", "")[:12]


def compare(old: Snapshot, new: Snapshot, ctx: Optional[dict] = None) -> List[Finding]:
    out: List[Finding] = []
    name = old.name
    tag = name.rsplit(":", 1)[-1] if ":" in name.rsplit("/", 1)[-1] else ""
    kind = tag_kind(tag)
    moved = old.digest != new.digest
    ctx = ctx or {}
    matching = ctx.get("matching_tags") or []
    sig_lost = old.signature.present and not new.signature.present

    if moved:
        ev = [f"baseline digest: {old.digest}", f"digest now:      {new.digest}",
              f"tag '{tag}' is " + {"exact": "a full version tag (should never move)",
                                    "floating": "a floating tag (moves on releases)"}.get(kind, "a named tag")]
        if matching:
            ev.append("the new digest is also published as: " + ", ".join(matching))
        elif ctx.get("version_tags_checked") is not None:
            ev.append(f"the new digest is not published under any other version tag "
                      f"(looked at {ctx['version_tags_checked']} version tags of {ctx['tags_seen']} in the repo)")
        looks_like_release = bool(matching) and kind == "floating"
        if kind == "exact":
            sev, why = "HIGH", ("A full version tag such as 1.2.3 names one release and should never change. "
                                "Someone re-pointed it, which is how a stolen publishing credential is used.")
        elif looks_like_release:
            sev, why = "LOW", ("A floating tag moved to a digest that is also published as a newer version tag, "
                               "which looks like a normal release. Confirm in the project's release notes.")
        else:
            sev, why = "MEDIUM", ("Floating tags such as latest move on every release, so a move alone is normal. "
                                  "But this digest is not published under any version tag we could see, which is "
                                  "also what a swapped image looks like.")
        if sig_lost:
            sev = "CRITICAL"
            why += " It also lost its signature, so nothing vouches for the new content."
        out.append(Finding("TAG_MOVED", name, sev, "CONFIRMED",
                           f"{name} now points at a different image ({SHORT(old.digest)} \u2192 {SHORT(new.digest)}).",
                           why, ev, fix="pin"))
    # signature
    if sig_lost:
        det = "no cosign signature tag or sigstore referrer was found for the new digest"
        out.append(Finding("SIGNATURE_MISSING", name, "HIGH" if not moved else "CRITICAL", "CONFIRMED",
                           f"{name} was signed at baseline and the image it points at now has no signature.",
                           "Anything that verifies signatures before deploying would now refuse this image; anything "
                           "that does not will run it without noticing.", [det], fix="kyverno"))
    elif old.signature.verified and new.signature.verified is False:
        out.append(Finding("SIGNER_CHANGED", name, "CRITICAL", "CONFIRMED",
                           f"{name} has a signature, but it no longer verifies against the signer you recorded.",
                           "The image was signed by someone else, or the signature does not match the content.",
                           [f"expected signer: {old.signature.signer}", new.signature.detail], fix="kyverno"))
    elif not moved and old.signature.present and new.signature.present and old.signature.object_digest \
            and new.signature.object_digest and old.signature.object_digest != new.signature.object_digest:
        out.append(Finding("SIGNATURE_REPLACED", name, "MEDIUM", "SUSPECTED",
                           f"The image digest is unchanged but its signature object was replaced.",
                           "Someone re-signed it. That is normal after key rotation and unusual otherwise.",
                           [f"signature object before: {old.signature.object_digest}",
                            f"signature object now:    {new.signature.object_digest}"], fix="kyverno"))
    # platforms / layers / config, per platform
    if set(old.platforms) != set(new.platforms):
        added = sorted(set(new.platforms) - set(old.platforms))
        gone = sorted(set(old.platforms) - set(new.platforms))
        out.append(Finding("PLATFORMS_CHANGED", name, "LOW", "CONFIRMED",
                           f"The set of platforms changed (added: {added or 'none'}, removed: {gone or 'none'}).",
                           "New or missing architectures are usually a release change, but a swapped image sometimes "
                           "ships only the platforms the attacker targets.", []))
    for plat in sorted(set(old.platforms) & set(new.platforms)):
        a, b = old.platforms[plat], new.platforms[plat]
        if a.manifest_digest == b.manifest_digest:
            continue
        added_layers = [l for l in b.layers if l not in a.layers]
        removed_layers = [l for l in a.layers if l not in b.layers]
        if added_layers:
            hist = b.history[-len(added_layers):] if b.history else []
            ev = [f"{plat}: {len(added_layers)} layer(s) added, {len(removed_layers)} removed "
                  f"({len(a.layers)} layers before, {len(b.layers)} now)"]
            ev += [f"added layer {SHORT(l)}" for l in added_layers]
            ev += [f"build step: {h}" for h in hist if h]
            out.append(Finding("NEW_LAYERS", name, "HIGH" if kind != "floating" else "MEDIUM", "CONFIRMED",
                               f"{name} ({plat}) has {len(added_layers)} layer(s) that the baseline did not have.",
                               "Added layers are new files in the image. A trusted image that gained a layer you did "
                               "not build is the signature of a tampered or trojaned image.", ev, fix="pin"))
        if a.entrypoint != b.entrypoint or a.cmd != b.cmd:
            out.append(Finding("ENTRYPOINT_CHANGED", name, "HIGH", "CONFIRMED",
                               f"{name} ({plat}) starts a different command than at baseline.",
                               "The start command decides what runs first. Changing it is the simplest way to run "
                               "attacker code in a trusted image.",
                               [f"entrypoint: {a.entrypoint} \u2192 {b.entrypoint}", f"cmd: {a.cmd} \u2192 {b.cmd}"], fix="pin"))
        env_added = sorted(set(b.env_names) - set(a.env_names))
        env_gone = sorted(set(a.env_names) - set(b.env_names))
        env_chg = sorted(k for k in set(a.env_names) & set(b.env_names) if a.env_hashes.get(k) != b.env_hashes.get(k))
        if env_added or env_gone or env_chg:
            out.append(Finding("ENV_CHANGED", name, "MEDIUM", "CONFIRMED",
                               f"{name} ({plat}) has different built-in environment variables.",
                               "Variables such as LD_PRELOAD, PATH or proxy settings can redirect a program without "
                               "changing its files. Values are never printed here, only names.",
                               [f"added: {env_added}", f"removed: {env_gone}", f"value changed: {env_chg}"], fix="pin"))
    return out


def run_check(client: Client, baseline: Dict[str, dict], use_cosign: bool = True, now: str = "",
              context: bool = True):
    """Returns (findings, unchanged, errors, count)."""
    findings: List[Finding] = []
    unchanged: List[str] = []
    errors: List[str] = []
    for name, entry in baseline.items():
        old = Snapshot.from_dict(entry)
        try:
            new = take_snapshot(client, name, old.expected_signer, use_cosign, now)
            ctx = release_context(client, name, new.digest) if context and new.digest != old.digest else None
        except Exception as e:  # network, parse, registry errors: report, keep going
            errors.append(f"{name}: {e}")
            findings.append(Finding("CHECK_FAILED", name, "LOW", "SUSPECTED", f"Could not re-check {name}: {e}",
                                    "A tag that can no longer be resolved may have been deleted or the registry is "
                                    "down. Nothing was compared.", []))
            continue
        fs = compare(old, new, ctx)
        if fs:
            findings.extend(fs)
        else:
            unchanged.append(name)
    return findings, unchanged, errors
