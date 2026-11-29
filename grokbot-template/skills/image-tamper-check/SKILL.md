---
name: image-tamper-check
description: >-
  Use this when checking container image tags for swaps, lost signatures or new
  layers with DigestWatch, comparing running pods to what was built, re-checking
  a baseline, or explaining DigestWatch findings in plain English.
---
# Image tamper check with DigestWatch

The question: **is the image behind this name still the one we approved, and is it the one running?**
Check only images the owner listed. Everything here is read-only.

## 1. Pick the command

| Goal | Command |
|---|---|
| Record the trusted state | `digestwatch baseline --list images.txt --out ~/digestwatch-runs/<slug>/baseline.json` |
| Re-check registries | `digestwatch check --baseline ~/digestwatch-runs/<slug>/baseline.json --out DIR --fixes` |
| Compare running pods | `digestwatch cluster --baseline baseline.json [--allowlist allowlist.json] [--context CTX] [--namespace NS] --out DIR` |
| CI gate | add `--fail-on HIGH` (exit code 2 when a finding is at or above that level) |

`images.txt` has one image per line. Add the signer when there is one: `ghcr.io/acme/app:1.4.2 key=cosign.pub`
or `identity=https://github.com/acme/app/.github/workflows/release.yml@refs/tags/v1.4.2 issuer=https://token.actions.githubusercontent.com`.
Add `tlog=skip` only for keys used without a transparency log (local or air-gapped).
`--out DIR` writes `digestwatch.json`, `.md`, `.txt`, `.sarif` and `fixes.md`. Keep the JSON as `latest.json`.
Registry credentials, if the repo is private: set `DIGESTWATCH_USER` and `DIGESTWATCH_PASSWORD` on the scan host.

## 2. Read the result
Start with the headline (`N findings, worst is ...`). Then each finding worst first. Fields: `id`, `severity`,
`status` (CONFIRMED or SUSPECTED), `summary`, `why`, `evidence`, `where`.

| Finding | What to tell the owner |
|---|---|
| TAG MOVED | The fingerprint behind the tag changed. Exact version tag: should never happen. Floating tag: check the release notes; evidence says whether the new digest is also a newer version tag. |
| SIGNATURE MISSING | It was signed at baseline; the new image has no signature. |
| SIGNER CHANGED | `cosign verify` against the recorded signer failed. |
| SIGNATURE REPLACED | Same image, new signature object. Fine after key rotation, odd otherwise. |
| NEW LAYERS | Layers the baseline did not have, with their build steps (secrets redacted). |
| ENTRYPOINT CHANGED / ENV CHANGED | Different start command, or different built-in variable names. |
| RUNNING ≠ BUILT | A pod runs a digest outside the baseline and allowlist. |
| CANNOT COMPARE | The node reported no registry digest for a container. Say what is unknown. |
| CHECK FAILED | The tag could not be resolved (deleted tag, registry down). Nothing was compared. |

Do not call anything "malicious" from a CONFIRMED move alone. The honest line is: "this changed, here is why
that matters, here is what would settle it."

## 3. Diff against the last run
Run with `--only-new --previous ~/digestwatch-runs/<slug>/latest.json` on scheduled runs so only new findings
come back. A finding the owner already acknowledged stays quiet until it changes.

## 4. Offer fixes, apply only on an explicit yes
`fixes.md` has ready-to-paste snippets: pin the image by digest (`image: repo@sha256:...`), and a Kyverno
`verifyImages` policy that refuses unsigned images (start it in `Audit` mode if the owner is unsure).
To apply one, follow the loop for **that one fix** only:
1. **Plan**: which file, deployment or policy; what could break (a pinned digest stops getting patch updates;
   an enforcing policy can block deploys of unsigned images that are fine today).
2. **Ask** for an explicit yes to that fix. Never from a routine. A yes to one is not a yes to the next.
3. **Snapshot**: save the current object, for example `kubectl get deploy NAME -o yaml > ~/digestwatch-runs/<slug>/before-NAME.yaml`.
4. **Apply** only what the plan said (edit the manifest in Git and open a pull request, or `kubectl apply` the
   one policy or `kubectl set image` to the baseline digest).
5. **Re-check**: re-run `digestwatch cluster` or `check`. Show before and after.
Never retag, push or delete in a registry. Registry credentials are the owner's job to rotate; tell them to.

## 5. If it looks like a real compromise
Say plainly: stop deploying that tag, do not run the image, tell the image's maintainers, compare the digest to the
pipeline's build log, check which clusters already pulled it (`digestwatch cluster`), and rotate any credential
that image could have seen. Offer to draft the message to the maintainers; do not send it yourself.
