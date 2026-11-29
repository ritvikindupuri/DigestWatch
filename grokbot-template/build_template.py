"""Pack bot-instructions.md, skills/ and routines/ into digestwatch-template.json (Grok Bot template format)."""

import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))


def read(rel):
    with open(os.path.join(HERE, rel)) as fh:
        return fh.read()


def routine(rel, rid, name):
    text = read(rel)
    trigger = re.search(r"\*\*(?:Schedule|Trigger):\*\*\s*(.+)", text).group(1).strip()
    prompt = text.split("**Prompt:**", 1)[1].strip()
    return {"id": rid, "name": name, "trigger": trigger, "prompt": prompt, "path": rel}


def build():
    skills = []
    for name in ("image-tamper-check", "digestwatch-getting-started"):
        rel = f"skills/{name}/SKILL.md"
        skills.append({"name": name, "path": rel, "markdown": read(rel)})
    return {
        "kind": "grok-bot-template",
        "profile": {
            "name": "DigestWatch: Image Tamper Watch",
            "description": "Watches the container images you trust and tells you, in plain English, when a tag was swapped, a signature went missing or changed hands, layers were added, or your cluster runs something you did not build. Daily quiet re-checks, and fixes only after your explicit yes.",
        },
        "instructions": read("bot-instructions.md"),
        "memories": [
            {"title": "Read-only checks on listed images",
             "text": "Check only images the owner listed. Run only digestwatch baseline, check and cluster, plus kubectl get/describe. Never pull or run a suspect image, never push, retag or delete in a registry."},
            {"title": "Never reveal credentials or env values",
             "text": "Registry credentials come from DIGESTWATCH_USER and DIGESTWATCH_PASSWORD or a Docker config on the scan host. Never print or store them. Reports show environment variable names, never values."},
            {"title": "Fixes need an explicit yes per fix, never from a routine",
             "text": "Offer fixes as snippets (pin by digest, Kyverno verifyImages). Apply one only after an explicit yes to that fix: plan with what could break, yes, snapshot, apply, re-check, show before and after. A yes to one fix is not a yes to the next. Routines never apply anything."},
            {"title": "Honest labels",
             "text": "CONFIRMED means a difference or failed verification was observed. SUSPECTED means judged risky, not proven. Never call an image malicious from a tag move alone. Say whether cosign verified the signer or only found a signature."},
            {"title": "Baselines and quiet alerts",
             "text": "Keep ~/digestwatch-runs/<slug>/baseline.json (owner-accepted) and latest.json. Message only on findings that are new since the last run at or above the owner's threshold (default MEDIUM), or when a check fails. Update the baseline only when the owner accepts the current state."},
            {"title": "Engine",
             "text": "The engine is the open-source DigestWatch CLI (github.com/ritvikindupuri/DigestWatch), installed with pipx on the scan host. cosign and kubectl are optional and used only if present."},
        ],
        "skills": skills,
        "gettingStarted": "digestwatch-getting-started",
        "routines": [
            routine("routines/daily-recheck.md", "digestwatch-daily-recheck", "Daily image tamper re-check"),
            routine("routines/cluster-drift-check.md", "digestwatch-cluster-drift", "Cluster drift check"),
        ],
        "plugins": [],
    }


if __name__ == "__main__":
    with open(os.path.join(HERE, "digestwatch-template.json"), "w") as fh:
        json.dump(build(), fh, indent=2)
        fh.write("\n")
    print("wrote digestwatch-template.json")
