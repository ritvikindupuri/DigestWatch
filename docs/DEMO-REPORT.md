# DigestWatch demo report

Everything below is real output from `bash demo/run-demo.sh`, saved in [`examples/`](../examples/) (full log: [`examples/demo-run.log`](../examples/demo-run.log)).

## Setup

- A `registry:2` container bound to `127.0.0.1:5055` only. Nothing was exposed to the internet. It was removed at the end.
- **Good image** `127.0.0.1:5055/demo/app`, tags `1.0.0` and `latest`: Alpine 3.20, one `RUN` layer, `ENTRYPOINT ["/bin/cat", "/app.txt"]`. Digest `sha256:d17d881d1d60b33f…`, 2 layers.
- Signed with a throwaway local cosign key (no transparency log; the private key lived in a temp folder that was deleted). `cosign verify` succeeded when baselined.
- The signed baseline is [`examples/baseline.json`](../examples/baseline.json).

## 1. Clean re-check

`digestwatch check` right after the baseline: `All clear: 2 image(s) checked, none changed since the baseline.` Cosign re-verified the signature. ([`check-clean`](../examples/check-clean/))

## 2. Tamper: a different image pushed over the same tags

A second image was built and pushed over `1.0.0` and `latest`: one extra `RUN` layer (a harmless marker file standing in for a trojaned layer), a different `ENTRYPOINT`, and an added `LD_PRELOAD` variable. It was not signed. The new digest was `sha256:abefa3609a1bace3…`, 3 layers.

`digestwatch check --fixes --fail-on HIGH` reported **10 findings, all CONFIRMED, worst CRITICAL, exit code 2**:

| Finding | Count | Severity | Detail |
|---|---|---|---|
| TAG MOVED | 2 (`1.0.0`, `latest`) | CRITICAL | `d17d881d1d60 → abefa3609a1b`. `1.0.0` is a full version tag that should never move; the new digest is not published under any other version tag; and it lost its signature |
| SIGNATURE MISSING | 2 | CRITICAL | Signed at baseline, no signature for the new digest |
| NEW LAYERS | 2 | HIGH for `1.0.0`, MEDIUM for `latest` | 1 layer added, 0 removed (2 layers before, 3 now). Build step shown: `RUN echo "# demo stand-in for a trojaned layer: harmless marker file" > /opt-backdoor.txt` |
| ENTRYPOINT CHANGED | 2 | HIGH | `['/bin/cat', '/app.txt'] → ['/bin/sh', '-c', 'cat /app.txt; cat /opt-backdoor.txt']` |
| ENVIRONMENT CHANGED | 2 | MEDIUM | Added `LD_PRELOAD` (name only; values are never printed) |

Reports: [`examples/check-tampered/`](../examples/check-tampered/) (text, Markdown, JSON, SARIF) and [`fixes.md`](../examples/check-tampered/fixes.md), which holds a pin-by-digest snippet for each tag and a Kyverno `verifyImages` policy.

## 3. Cluster drift

No cluster was started. The comparison ran on a kubectl-shaped pod listing ([`examples/pods-synthetic.json`](../examples/pods-synthetic.json)) built by `demo/make_pods.py` from the real digests: one pod on the baselined digest, one on the tampered digest. `digestwatch cluster` reported **1 finding**: `RUNNING ≠ BUILT` (HIGH, CONFIRMED) for `prod/app-tampered-1`, with the running digest and the allowed digest, and counted 2 containers seen and 1 matching. This exercises the comparison, not `kubectl` itself.

## What was not exercised

- A real cluster and `kubectl get pods` (the `kubectl` path is a thin wrapper and was not run in the demo).
- Keyless cosign verification and attestations.
- Docker Hub, GHCR or any other real registry, and registry authentication.
- Multi-platform images (the demo image has one platform; image indexes are covered by a unit test with a fake registry, not by the demo).
