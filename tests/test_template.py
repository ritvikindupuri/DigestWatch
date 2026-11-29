import json, os, subprocess, sys

HERE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "grokbot-template")


def test_template_builds_and_is_current():
    subprocess.run([sys.executable, os.path.join(HERE, "build_template.py")], check=True)
    t = json.load(open(os.path.join(HERE, "digestwatch-template.json")))
    assert t["kind"] == "grok-bot-template" and t["gettingStarted"] == "digestwatch-getting-started"
    assert {s["name"] for s in t["skills"]} == {"image-tamper-check", "digestwatch-getting-started"}
    assert len(t["routines"]) == 2 and all(r["trigger"] and r["prompt"] for r in t["routines"])
    assert any("explicit yes" in m["text"].lower() for m in t["memories"])
