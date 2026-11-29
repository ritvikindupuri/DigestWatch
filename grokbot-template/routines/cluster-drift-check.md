# Routine: cluster drift check

**Schedule:** daily at 08:15 in the owner's timezone, and again after any deploy I tell you about.

**Prompt:**

Compare what my cluster is running with what I built, using the image-tamper-check skill.
1. Run `digestwatch cluster --baseline ~/digestwatch-runs/<slug>/baseline.json [--allowlist <saved path>] --context <saved context> --out ~/digestwatch-runs/<slug>/cluster-<today>/`.
2. Message me only about RUNNING ≠ BUILT findings that are new since the last run (compare with the previous `digestwatch.json`): the pod, namespace, running digest, allowed digests, why it matters, and the fix (pin the workload to the baseline digest).
3. If kubectl cannot reach the cluster, tell me once.
If every running container matches, do not message me. Log the counts.
This is a routine: read-only. Never apply a fix, never restart or edit a workload. Wait for my explicit yes in chat for each fix.
