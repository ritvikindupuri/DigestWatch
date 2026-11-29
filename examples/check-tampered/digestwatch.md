# DigestWatch check report

**10 finding(s) across 2 image(s): worst is CRITICAL. 10 CONFIRMED, 0 SUSPECTED.**

## CRITICAL: TAG MOVED (CONFIRMED)
`127.0.0.1:5055/demo/app:1.0.0`

- **What changed:** 127.0.0.1:5055/demo/app:1.0.0 now points at a different image (d17d881d1d60 → abefa3609a1b).
- **Why it matters:** A full version tag such as 1.2.3 names one release and should never change. Someone re-pointed it, which is how a stolen publishing credential is used. It also lost its signature, so nothing vouches for the new content.
  - `baseline digest: sha256:d17d881d1d60b33ffe921f31c31a602026763b5415c29d58de871ece048d5dbd`
  - `digest now:      sha256:abefa3609a1bace3c9b77c4239b33e467e7f665916bc3eb151838829ce5d3106`
  - `tag '1.0.0' is a full version tag (should never move)`
  - `the new digest is not published under any other version tag (looked at 1 version tags of 3 in the repo)`

## CRITICAL: SIGNATURE MISSING (CONFIRMED)
`127.0.0.1:5055/demo/app:1.0.0`

- **What changed:** 127.0.0.1:5055/demo/app:1.0.0 was signed at baseline and the image it points at now has no signature.
- **Why it matters:** Anything that verifies signatures before deploying would now refuse this image; anything that does not will run it without noticing.
  - `no cosign signature tag or sigstore referrer was found for the new digest`

## CRITICAL: TAG MOVED (CONFIRMED)
`127.0.0.1:5055/demo/app:latest`

- **What changed:** 127.0.0.1:5055/demo/app:latest now points at a different image (d17d881d1d60 → abefa3609a1b).
- **Why it matters:** A floating tag moved to a digest that is also published as a newer version tag, which looks like a normal release. Confirm in the project's release notes. It also lost its signature, so nothing vouches for the new content.
  - `baseline digest: sha256:d17d881d1d60b33ffe921f31c31a602026763b5415c29d58de871ece048d5dbd`
  - `digest now:      sha256:abefa3609a1bace3c9b77c4239b33e467e7f665916bc3eb151838829ce5d3106`
  - `tag 'latest' is a floating tag (moves on releases)`
  - `the new digest is also published as: 1.0.0`

## CRITICAL: SIGNATURE MISSING (CONFIRMED)
`127.0.0.1:5055/demo/app:latest`

- **What changed:** 127.0.0.1:5055/demo/app:latest was signed at baseline and the image it points at now has no signature.
- **Why it matters:** Anything that verifies signatures before deploying would now refuse this image; anything that does not will run it without noticing.
  - `no cosign signature tag or sigstore referrer was found for the new digest`

## HIGH: NEW LAYERS (CONFIRMED)
`127.0.0.1:5055/demo/app:1.0.0`

- **What changed:** 127.0.0.1:5055/demo/app:1.0.0 (single) has 1 layer(s) that the baseline did not have.
- **Why it matters:** Added layers are new files in the image. A trusted image that gained a layer you did not build is the signature of a tampered or trojaned image.
  - `single: 1 layer(s) added, 0 removed (2 layers before, 3 now)`
  - `added layer f0a5bea71c6c`
  - `build step: RUN echo "# demo stand-in for a trojaned layer: harmless marker file" > /opt-backdoor.txt`

## HIGH: ENTRYPOINT CHANGED (CONFIRMED)
`127.0.0.1:5055/demo/app:1.0.0`

- **What changed:** 127.0.0.1:5055/demo/app:1.0.0 (single) starts a different command than at baseline.
- **Why it matters:** The start command decides what runs first. Changing it is the simplest way to run attacker code in a trusted image.
  - `entrypoint: ['/bin/cat', '/app.txt'] → ['/bin/sh', '-c', 'cat /app.txt; cat /opt-backdoor.txt']`
  - `cmd: [] → []`

## HIGH: ENTRYPOINT CHANGED (CONFIRMED)
`127.0.0.1:5055/demo/app:latest`

- **What changed:** 127.0.0.1:5055/demo/app:latest (single) starts a different command than at baseline.
- **Why it matters:** The start command decides what runs first. Changing it is the simplest way to run attacker code in a trusted image.
  - `entrypoint: ['/bin/cat', '/app.txt'] → ['/bin/sh', '-c', 'cat /app.txt; cat /opt-backdoor.txt']`
  - `cmd: [] → []`

## MEDIUM: ENVIRONMENT CHANGED (CONFIRMED)
`127.0.0.1:5055/demo/app:1.0.0`

- **What changed:** 127.0.0.1:5055/demo/app:1.0.0 (single) has different built-in environment variables.
- **Why it matters:** Variables such as LD_PRELOAD, PATH or proxy settings can redirect a program without changing its files. Values are never printed here, only names.
  - `added: ['LD_PRELOAD']`
  - `removed: []`
  - `value changed: []`

## MEDIUM: NEW LAYERS (CONFIRMED)
`127.0.0.1:5055/demo/app:latest`

- **What changed:** 127.0.0.1:5055/demo/app:latest (single) has 1 layer(s) that the baseline did not have.
- **Why it matters:** Added layers are new files in the image. A trusted image that gained a layer you did not build is the signature of a tampered or trojaned image.
  - `single: 1 layer(s) added, 0 removed (2 layers before, 3 now)`
  - `added layer f0a5bea71c6c`
  - `build step: RUN echo "# demo stand-in for a trojaned layer: harmless marker file" > /opt-backdoor.txt`

## MEDIUM: ENVIRONMENT CHANGED (CONFIRMED)
`127.0.0.1:5055/demo/app:latest`

- **What changed:** 127.0.0.1:5055/demo/app:latest (single) has different built-in environment variables.
- **Why it matters:** Variables such as LD_PRELOAD, PATH or proxy settings can redirect a program without changing its files. Values are never printed here, only names.
  - `added: ['LD_PRELOAD']`
  - `removed: []`
  - `value changed: []`
