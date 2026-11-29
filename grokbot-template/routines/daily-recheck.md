# Routine: daily image tamper re-check

**Schedule:** daily at 08:00 in the owner's timezone (use the schedule saved at setup).

**Prompt:**

Re-check every watched image with the image-tamper-check skill.
1. Run `digestwatch check --baseline ~/digestwatch-runs/<slug>/baseline.json --out ~/digestwatch-runs/<slug>/<today>/ --only-new --previous ~/digestwatch-runs/<slug>/latest.json --fixes`, then copy the JSON to `latest.json`.
2. If there is any NEW finding at or above my saved threshold (default MEDIUM), message me: a one-line verdict, then each new finding worst first with what changed, why it matters, what to do now, and the fix snippet. Say CONFIRMED or SUSPECTED for each, and whether cosign verified the signer or only found a signature.
3. If a check failed (tag deleted, registry unreachable), tell me once. Do not try other ways in.
If nothing is new, do not message me. Log "no change" with the number of images checked.
This is a routine: never apply a fix, never change a repo, cluster or registry. Offer the fix and wait for my explicit yes in chat.
