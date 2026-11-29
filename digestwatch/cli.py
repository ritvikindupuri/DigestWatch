"""digestwatch: baseline, check and cluster commands. Read-only: never pushes, pulls layers, or changes a cluster."""
import argparse
import datetime
import json
import os
import sys

from . import __version__
from .checker import run_check
from .cluster import allowed_from_baseline, check_pods, kubectl_pods, load_allowlist
from .fixes import snippets_for
from .models import Report, SEV_ORDER
from .refs import parse_list
from .registry import Client
from .report import headline, to_json, to_markdown, to_sarif, to_text
from .snapshot import cosign_path, take_snapshot


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_baseline(path):
    try:
        data = json.load(open(path))
    except (OSError, ValueError) as e:
        sys.exit(f"digestwatch: cannot read baseline {path}: {e}")
    return data["images"]


def emit(report: Report, args, baseline=None):
    text = to_text(report)
    print(text)
    if args.out:
        os.makedirs(args.out, exist_ok=True)
        open(os.path.join(args.out, "digestwatch.json"), "w").write(to_json(report))
        open(os.path.join(args.out, "digestwatch.txt"), "w").write(text)
        open(os.path.join(args.out, "digestwatch.md"), "w").write(to_markdown(report))
        open(os.path.join(args.out, "digestwatch.sarif"), "w").write(to_sarif(report))
        if args.fixes and baseline is not None:
            open(os.path.join(args.out, "fixes.md"), "w").write(snippets_for(report.findings, baseline))
    if args.json:
        open(args.json, "w").write(to_json(report))
    if args.sarif:
        open(args.sarif, "w").write(to_sarif(report))
    if args.fixes and not args.out and baseline is not None and report.findings:
        print("\nFix snippets (nothing applied):\n" + snippets_for(report.findings, baseline))
    if args.fail_on and any(SEV_ORDER[f.severity] >= SEV_ORDER[args.fail_on] for f in report.findings):
        return 2
    return 0


def cmd_baseline(args):
    client = Client()
    images = {}
    entries = parse_list(open(args.list).read()) if args.list else []
    from .refs import WatchEntry
    entries += [WatchEntry(i, {}) for i in args.image]
    if not entries:
        sys.exit("digestwatch baseline: give --list FILE or one or more --image REF")
    for e in entries:
        opts = dict(e.opts)
        if args.cosign_key and "key" not in opts:
            opts["key"] = args.cosign_key
        if args.tlog_skip:
            opts["tlog"] = "skip"
        if args.identity and "identity" not in opts:
            opts["identity"], opts["issuer"] = args.identity, args.issuer or ""
        snap = take_snapshot(client, e.ref, opts, use_cosign=not args.no_cosign, now=now())
        images[snap.name] = snap.to_dict()
        s = snap.signature
        if s.verified:
            sig = f"signature verified by cosign ({s.signer})"
        elif s.present:
            sig = "signature found, not verified (" + ("cosign not available or --no-cosign" if (opts.get("key") or opts.get("identity")) else "no signer given") + ")"
        else:
            sig = "unsigned"
        print(f"baselined {snap.name}  {snap.digest[:19]}…  {len(snap.platforms)} platform(s)  {sig}")
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    json.dump({"tool": "digestwatch", "version": __version__, "created": now(), "images": images},
              open(args.out, "w"), indent=2)
    print(f"wrote {args.out}  (cosign {'found' if cosign_path() else 'not found: signature presence only'})")
    return 0


def cmd_check(args):
    baseline = load_baseline(args.baseline)
    findings, unchanged, errors = run_check(Client(), baseline, use_cosign=not args.no_cosign, now=now(),
                                            context=not args.no_context)
    notes = []
    if not cosign_path() or args.no_cosign:
        notes.append("cosign was not used: signature checks look for a signature's presence only, not who signed it.")
    r = Report("check", len(baseline), findings, unchanged, errors, notes, now(), __version__)
    if args.only_new and args.previous:
        prev = {f["id"] + "|" + f["image"] + "|" + f.get("where", "") for f in json.load(open(args.previous))["findings"]}
        r.findings = [f for f in r.findings if f.key() not in prev]
    return emit(r, args, baseline)


def cmd_cluster(args):
    baseline = load_baseline(args.baseline) if args.baseline else {}
    allowed = allowed_from_baseline(baseline) if baseline else {}
    if args.allowlist:
        for k, v in load_allowlist(open(args.allowlist).read()).items():
            allowed.setdefault(k, set()).update(v)
    if not allowed:
        sys.exit("digestwatch cluster: give --baseline FILE and/or --allowlist FILE")
    try:
        pods = json.load(open(args.pods_file)) if args.pods_file else kubectl_pods(args.context, args.namespace)
    except (RuntimeError, OSError, ValueError) as e:
        sys.exit(f"digestwatch cluster: {e}")
    findings, stats = check_pods(pods, allowed, args.report_untracked)
    notes = [f"{stats['containers_seen']} containers seen, {stats['matching']} match, {stats['skipped']} skipped "
             f"(image not in baseline/allowlist, or no digest reported)."]
    r = Report("cluster", stats["containers_seen"] - stats["skipped"], findings, [], [], notes, now(), __version__)
    return emit(r, args, baseline)


def main(argv=None):
    p = argparse.ArgumentParser(prog="digestwatch", description=__doc__)
    p.add_argument("--version", action="version", version="digestwatch " + __version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--out", help="write digestwatch.json/.txt/.md/.sarif (and fixes.md) to this folder")
        sp.add_argument("--json", help="write JSON report to this file")
        sp.add_argument("--sarif", help="write SARIF report to this file")
        sp.add_argument("--fixes", action="store_true", help="include ready-to-paste fix snippets (never applied)")
        sp.add_argument("--fail-on", choices=["CRITICAL", "HIGH", "MEDIUM", "LOW"],
                        help="exit 2 if any finding is at or above this severity")

    b = sub.add_parser("baseline", help="record digests, layers, config and signature facts for images")
    b.add_argument("--list", help="file with one image per line (optional key=PUB identity=... issuer=... tlog=skip)")
    b.add_argument("--image", action="append", default=[], help="an image reference (repeatable)")
    b.add_argument("--cosign-key", help="cosign public key that must have signed these images")
    b.add_argument("--identity", help="keyless signer identity (needs --issuer)")
    b.add_argument("--issuer", help="keyless OIDC issuer")
    b.add_argument("--tlog-skip", action="store_true", help="key-signed without a transparency log entry (local use)")
    b.add_argument("--no-cosign", action="store_true", help="do not call cosign even if installed")
    b.add_argument("--out", default="digestwatch-baseline.json")
    b.set_defaults(fn=cmd_baseline)

    c = sub.add_parser("check", help="re-resolve each baselined tag and flag changes")
    c.add_argument("--baseline", required=True)
    c.add_argument("--no-cosign", action="store_true")
    c.add_argument("--no-context", action="store_true", help="skip the release-pattern lookup of sibling tags")
    c.add_argument("--only-new", action="store_true", help="drop findings already in --previous report JSON")
    c.add_argument("--previous", help="earlier digestwatch.json, used with --only-new")
    common(c)
    c.set_defaults(fn=cmd_check)

    k = sub.add_parser("cluster", help="compare running pods' imageIDs against the baseline or an allowlist")
    k.add_argument("--baseline")
    k.add_argument("--allowlist", help="pipeline-produced JSON or `repo@sha256:...` lines")
    k.add_argument("--context", help="kubectl context")
    k.add_argument("--namespace", help="one namespace (default: all)")
    k.add_argument("--pods-file", help="read `kubectl get pods -o json` output from a file instead of calling kubectl")
    k.add_argument("--report-untracked", action="store_true", help="also list running images that are not tracked")
    common(k)
    k.set_defaults(fn=cmd_cluster)

    args = p.parse_args(argv)
    try:
        return args.fn(args)
    except Exception as e:
        print(f"digestwatch: {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
