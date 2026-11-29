"""Build a kubectl-shaped `get pods -o json` document: one pod running the baselined digest, one running the bad one.
Synthetic on purpose: it only exercises the cluster comparison, it is not output from a real cluster."""
import json
import sys

baseline_path, image, bad_digest = sys.argv[1:4]
good = json.load(open(baseline_path))["images"][image]["digest"]
repo = image.rsplit(":", 1)[0]


def pod(name, digest):
    return {"metadata": {"name": name, "namespace": "prod"},
            "status": {"containerStatuses": [{"name": "app", "image": image, "imageID": f"{repo}@{digest}"}]}}


print(json.dumps({"items": [pod("app-good-0", good), pod("app-tampered-1", bad_digest)]}, indent=2))
