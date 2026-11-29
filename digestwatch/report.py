import json
from typing import List

from .models import Report, SEV_ORDER

ORDER = lambda f: (-SEV_ORDER[f.severity], f.image)


def headline(r: Report) -> str:
    if not r.findings:
        return (f"All clear: {r.images_checked} image(s) checked, none changed since the baseline."
                if r.mode == "check" else f"All clear: {r.images_checked} running container(s) match what was built.")
    n = len(r.findings)
    conf = sum(1 for f in r.findings if f.status == "CONFIRMED")
    noun = "image(s)" if r.mode == "check" else "container(s)"
    return (f"{n} finding(s) across {r.images_checked} {noun}: worst is {r.worst()}. "
            f"{conf} CONFIRMED, {n - conf} SUSPECTED.")


def to_text(r: Report) -> str:
    out = [f"DigestWatch {r.mode} report" + (f"  ({r.generated_at})" if r.generated_at else ""), "",
           headline(r), ""]
    for f in sorted(r.findings, key=ORDER):
        out.append(f"[{f.severity}] {f.title}  ({f.status})  {f.image}" + (f"  @ {f.where}" if f.where else ""))
        out.append(f"  What changed:   {f.summary}")
        out.append(f"  Why it matters: {f.why}")
        for e in f.evidence:
            if e:
                out.append(f"    - {e}")
        out.append("")
    if r.unchanged:
        out.append("Unchanged: " + ", ".join(r.unchanged))
    for n in r.notes:
        out.append("Note: " + n)
    if r.errors:
        out.append("Errors: " + "; ".join(r.errors))
    out.append("")
    out.append("CONFIRMED = a difference or failed check observed directly. SUSPECTED = judged risky from patterns, "
               "not proven malicious.")
    return "\n".join(out)


def to_markdown(r: Report) -> str:
    out = [f"# DigestWatch {r.mode} report", "", f"**{headline(r)}**", ""]
    for f in sorted(r.findings, key=ORDER):
        out += [f"## {f.severity}: {f.title} ({f.status})", f"`{f.image}`" + (f" in `{f.where}`" if f.where else ""), "",
                f"- **What changed:** {f.summary}", f"- **Why it matters:** {f.why}"]
        out += [f"  - `{e}`" for e in f.evidence if e]
        out.append("")
    if r.unchanged:
        out += ["Unchanged: " + ", ".join(f"`{u}`" for u in r.unchanged), ""]
    for n in r.notes:
        out.append(f"> {n}")
    return "\n".join(out)


def to_json(r: Report) -> str:
    return json.dumps(r.to_dict(), indent=2)


def to_sarif(r: Report) -> str:
    level = {"CRITICAL": "error", "HIGH": "error", "MEDIUM": "warning", "LOW": "note", "INFO": "note"}
    rules, seen = [], set()
    for f in r.findings:
        if f.id not in seen:
            seen.add(f.id)
            rules.append({"id": f"digestwatch/{f.id}", "name": f.title, "shortDescription": {"text": f.title}})
    results = [{
        "ruleId": f"digestwatch/{f.id}", "level": level[f.severity],
        "message": {"text": f"{f.summary} {f.why} [{f.status}]"},
        "locations": [{"physicalLocation": {"artifactLocation": {"uri": f.image}}}],
        "properties": {"severity": f.severity, "status": f.status, "where": f.where, "evidence": f.evidence},
    } for f in sorted(r.findings, key=ORDER)]
    return json.dumps({"version": "2.1.0", "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
                       "runs": [{"tool": {"driver": {"name": "DigestWatch", "version": r.tool_version,
                                                     "informationUri": "https://github.com/ritvikindupuri/DigestWatch",
                                                     "rules": rules}}, "results": results}]}, indent=2)
