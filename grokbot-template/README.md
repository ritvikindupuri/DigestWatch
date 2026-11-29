# DigestWatch Grok Bot template

This folder is the bot. Import it and you get an image tamper watch that tells you, in plain English, when an image you trust is no longer the one you trusted.

| File | What it is |
|---|---|
| `digestwatch-template.json` | The packed template (profile, instructions, memories, skills, getting-started, routines). Rebuild with `python3 build_template.py` after editing the Markdown. |
| `bot-instructions.md` | The bot's persona, what it checks, hard rules (read-only, no secrets, explicit yes per fix, honest labels) and how it talks. |
| `skills/digestwatch-getting-started/SKILL.md` | The first conversation: which images and registries, signing, cluster, schedule and threshold. |
| `skills/image-tamper-check/SKILL.md` | How to run baseline, check and cluster, read the findings, and apply a fix only after an explicit yes. |
| `routines/daily-recheck.md` | Daily registry re-check; messages only on new findings. |
| `routines/cluster-drift-check.md` | Daily comparison of running pods against what was built; read-only. |

## What a conversation looks like

> **Bot:** Heads up: `ghcr.io/acme/api:1.4.2` now points at a different image than the one you approved (CRITICAL, CONFIRMED). A full version tag should never change, and the new image also has no signature. I did not pull or run it.
> **What to do now:** stop deploys of that tag, check the build log for the digest you approved, rotate the registry credentials.
> **Fix I can apply, only if you say yes:** pin `api` to the approved digest `sha256:d17d…` in `deploy/api.yaml` and open a pull request.
>
> **You:** Yes, pin it.
>
> **Bot:** Plan: edit one line in `deploy/api.yaml`; a pinned digest stops getting patch updates until you change it. Snapshot saved. PR opened. Re-check: the file now names the approved digest.
