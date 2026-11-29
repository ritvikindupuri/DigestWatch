# DigestWatch cluster report

**1 finding(s) across 2 container(s): worst is HIGH. 1 CONFIRMED, 0 SUSPECTED.**

## HIGH: RUNNING ≠ BUILT (CONFIRMED)
`127.0.0.1:5055/demo/app:1.0.0` in `prod/app-tampered-1`

- **What changed:** prod/app-tampered-1 container 'app' runs an image that is not the one you built or baselined.
- **Why it matters:** The node pulled a digest your pipeline never produced. The tag may have been swapped, or someone deployed from outside your pipeline.
  - `running digest:  sha256:abefa3609a1bace3c9b77c4239b33e467e7f665916bc3eb151838829ce5d3106`
  - `allowed digests: sha256:d17d881d1d60`

> 2 containers seen, 1 match, 0 skipped (image not in baseline/allowlist, or no digest reported).