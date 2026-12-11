<p align="center">
  <img src="docs/assets/logo.png" alt="" width="96">
</p>

<h1 align="center">DigestWatch</h1>

<p align="center">Know when an image you trust is no longer the image you trusted: swapped tags, lost signatures, new layers and clusters running what you never built</p>

<p align="center">
  <img alt="Image tamper watch" src="https://img.shields.io/badge/Image-tamper%20watch-444">
  <img alt="Registries and Kubernetes" src="https://img.shields.io/badge/Registries%20%2B%20Kubernetes-read--only-444">
  <img alt="cosign optional" src="https://img.shields.io/badge/cosign-optional-444">
  <img alt="Python 3.9+" src="https://img.shields.io/badge/Python-3.9%2B-2a2a2a">
  <a href="TEMPLATE_LINK"><img alt="Get the bot" src="https://img.shields.io/badge/Get%20the%20bot-x.ai-444"></a>
</p>

**Technical documentation:** [DigestWatch Technical Documentation (PDF)](docs/DigestWatch_Technical_Documentation.pdf).


## Overview

DigestWatch is a Grok Bot that watches the container images your organization trusts and tells you, in plain English, when one of them is no longer the image you approved. It answers one question: **is the image behind this name still the one we trusted, and is that the one actually running?** This repo is the recipe: open the [Bot template link](TEMPLATE_LINK) and import the bot, or create the bot by hand from [`grokbot-template/digestwatch-template.json`](grokbot-template/digestwatch-template.json).

A vulnerability scanner reads what is inside an image. It does not notice that the image behind a trusted tag was replaced. That is how the March 2026 [Trivy Docker Hub compromise](https://www.docker.com/blog/trivy-supply-chain-compromise-what-docker-hub-users-should-know/) worked: stolen credentials replaced official tags, including `latest`, with a secret stealer. The January 2025 Kong image hijack worked the same way. DigestWatch records what you trusted, re-checks it every day, and speaks up only when something new has changed.

The bot calls the **DigestWatch engine** (`digestwatch` CLI) in this repo. The engine only reads: registry HTTP APIs, `cosign verify` and `kubectl get pods`. The CLI also runs on its own in CI.

| What it catches | How |
|-----------------|-----|
| **TAG MOVED** | The digest behind a tag differs from the baseline. A full version tag (`1.4.2`) should never move; a floating tag (`latest`) is judged by whether the new digest is also published as a newer version tag |
| **SIGNATURE MISSING / SIGNER CHANGED / SIGNATURE REPLACED** | The image was signed at baseline and now has no signature, no longer verifies against the signer you recorded (cosign), or its signature object was swapped |
| **NEW LAYERS** | Layers the baseline did not have, with their build steps (secret-looking values redacted), diffed from the image config |
| **ENTRYPOINT CHANGED / ENV CHANGED** | A different start command, or different built-in environment variable names (values are never printed) |
| **PLATFORMS CHANGED** | An architecture was added or removed from a multi-platform image |
| **RUNNING ≠ BUILT** | A running pod's image digest (from `kubectl`) is not in the baseline or in your pipeline's allowlist |

A local demo with a signed image, then a different image pushed over the same tags, produced **10 findings, all CONFIRMED: 2 tag moves and 2 missing signatures (all CRITICAL), 2 changed entrypoints, 2 changed environments, and 2 sets of added layers** (the exit code for a `--fail-on HIGH` gate was 2). An unchanged re-check right before it was clean. Full results: [docs/DEMO-REPORT.md](docs/DEMO-REPORT.md). The recording is [docs/demo.mp4](docs/demo.mp4).

**Guardrails**

- Read-only. The engine never pushes, retags, deletes or pulls layers. It reads manifests and config blobs over the registry API. The bot never pulls or runs a suspect image to look inside it.
- Only images you listed. It adds a new image to the watch list only when you say so.
- No secrets in reports. Registry credentials come from `DIGESTWATCH_USER` / `DIGESTWATCH_PASSWORD` or your Docker config on the scan host. Reports show environment variable names, never values, and redact secret-looking build arguments.
- Fixes need an explicit yes, one fix at a time, and never from a routine. The bot proposes a plan with what could break, waits for your yes, saves a snapshot, applies it, re-checks, and shows before and after.
- Scheduled runs stay quiet unless a finding is new since the last run at or above your threshold, or a check fails.

## Key features

- **Built for the gap scanners leave.** It watches whether the image changed, not what vulnerabilities it contains.
- **Plain-English report.** One verdict line, then each finding worst first: what changed, why it matters, and what to do now.
- **Honest labels.** CONFIRMED means a difference or failed verification was observed directly. SUSPECTED means judged risky from patterns and not proven malicious. A tag move alone is never called "malicious".
- **Release-pattern context.** A moved floating tag is graded LOW when the new digest is also published under a newer version tag, MEDIUM when it is published under none, and a moved version tag is HIGH. A move plus a lost signature is CRITICAL.
- **Works with what you have.** Pure HTTP against any OCI or Docker registry (anonymous or basic auth, with the bearer-token flow). `cosign` and `kubectl` are used only if already installed. Without cosign it checks that a signature exists and says it did not check who made it.
- **Cluster drift.** `digestwatch cluster` compares running pods' imageIDs with the baseline, or with an allowlist your pipeline produces.
- **Fix snippets.** Pin by digest and a Kyverno `verifyImages` policy, ready to paste. Nothing is applied by the engine.
- **CI gate.** Plain text, Markdown, JSON and SARIF output, and `--fail-on HIGH` exits 2.
- **Two quiet routines.** A daily registry re-check and a daily cluster drift check. Neither applies a fix.
- **Shareable template.** Profile, instructions, six memories, two skills and two routines. No plugins.

## System architecture

<p align="center">
  <img src="docs/assets/architecture-v5.png" alt="How DigestWatch works" width="900">
</p>

1. **You** name the images and registries to watch. Checks run when you ask in chat, on a daily schedule, or after a deploy. You say yes or no to each fix; nothing is changed until you do.
2. **DigestWatch**, the Grok Bot, takes the request and loads the last state you accepted as trusted: each image's digest, its layers, and who signed it, if you recorded a signer.
3. **Engine.** The `digestwatch` command-line tool takes a fresh snapshot of every image in that baseline. The comparer then checks whether a tag moved, a signature went missing or changed hands, or the image gained layers or a different start command.
4. **Read-only sources.** The tool only reads. It asks the registry what each tag points at and what the image contains, checks for a signature when one is expected, and, if you have a cluster, looks at the image IDs of running pods.
5. **Report.** You get a plain-English report of what changed, with a severity and whether each finding is CONFIRMED or SUSPECTED. The same result can fail a CI job at a threshold you set, and it offers ready-to-paste fixes, such as pinning an image by digest, but never applies them on its own. The bot messages you only about what is new.

## Tech stack

| Component | Role |
|-----------|------|
| Grok Bot app | Profile, instructions, memories, skills, getting-started skill, and the two routines. |
| DigestWatch engine | Python 3.9+ standard library only. The `digestwatch` CLI the bot calls, also usable on its own in CI. |
| Registry client | `urllib`: manifests, indexes, config blobs, tag lists, OCI referrers, bearer-token auth. |
| cosign (optional) | `cosign verify` against a recorded key or keyless identity. |
| kubectl (optional) | `kubectl get pods -o json`, or a saved pod listing with `--pods-file`. |
| Outputs | Text, Markdown, JSON, SARIF; exit code 2 for a CI gate. |
| Tests | pytest (10 tests, using a small in-process registry; no Docker needed). |

## Setup instructions

You need a Grok Bot account. Install the engine on the machine that will run the checks. It needs network access to your registries, and `kubectl` access to a cluster if you want drift checks. `cosign` is optional.

### 1. Get the bot

Open the [DigestWatch Bot template](TEMPLATE_LINK) and import the bot. You can also build it by hand from the recipe below. The getting-started skill runs on the first chat.

### 2. Name your images

Tell the bot which images and registries to watch, how you sign them (a cosign key or a keyless identity, or not at all), and which cluster and namespaces to compare against, if any.

### 3. Install the engine

```bash
pipx install git+https://github.com/ritvikindupuri/DigestWatch
digestwatch --version
```

Or from a clone:

```bash
git clone https://github.com/ritvikindupuri/DigestWatch.git
cd DigestWatch
pip install .
```

### Optional: customize or build by hand

Grok Bot shares a Bot template link, not a JSON import. The JSON file is the recipe. To build the bot by hand:

1. Name it **DigestWatch**, paste the profile description from the JSON, and paste [`grokbot-template/bot-instructions.md`](grokbot-template/bot-instructions.md) as its instructions.
2. Add the six memories: read-only checks on listed images, no credentials or env values, a yes for each fix, honest labels, baselines with quiet alerts, and the engine.
3. Add [`grokbot-template/skills/image-tamper-check/SKILL.md`](grokbot-template/skills/image-tamper-check/SKILL.md) and [`grokbot-template/skills/digestwatch-getting-started/SKILL.md`](grokbot-template/skills/digestwatch-getting-started/SKILL.md). The second one runs first.
4. Add the two routines from [`grokbot-template/routines/`](grokbot-template/routines/). Leave plugins empty.

After editing a skill or the instructions, rebuild the JSON with `python3 grokbot-template/build_template.py`.

| Path | What it is |
|------|------------|
| `grokbot-template/digestwatch-template.json` | Profile, instructions, memories, skills and the two routines. No plugins. |
| `grokbot-template/bot-instructions.md` | What the bot checks, its hard rules and how it talks. |
| `grokbot-template/skills/image-tamper-check/SKILL.md` | How to run each command, read findings, and apply a fix after an explicit yes. |
| `grokbot-template/skills/digestwatch-getting-started/SKILL.md` | First conversation and routine setup. |
| `grokbot-template/routines/daily-recheck.md` | Daily registry re-check; messages only on new findings. |
| `grokbot-template/routines/cluster-drift-check.md` | Daily running-vs-built comparison; read-only. |
| `digestwatch/` | The engine: registry client, snapshot, checker, cluster, fixes, reports, CLI. |
| `docs/DigestWatch_Technical_Documentation.pdf` | Technical documentation: how each check works, the rules, the CLI and the limits. |
| `docs/DEMO-REPORT.md` | Full demo results. |
| `docs/assets/logo.png` | The DigestWatch icon used above: a purple hexagon. |
| `docs/assets/architecture-v5.svg`, `docs/assets/architecture-v5.png` | The figure above. |
| `demo/` | The script that rebuilds the local demo. |
| `examples/` | Saved reports and the log from the demo run. |

## Usage guide

Chat with the bot. You can also run the engine yourself in a terminal or in CI. Answer one question at a time.

### 1. First conversation

1. Which images. `ghcr.io/acme/api:1.4.2 and postgres:16.`
2. Which registries, and are any private. `GitHub Container Registry and Docker Hub. ghcr is private.`
3. How you sign. `cosign, key file at ~/keys/cosign.pub.` or `We don't sign.`
4. A cluster. `Kubernetes context prod, namespace api. Our pipeline writes allowlist.json.` or `No cluster.`
5. Alerts. `Daily at 8 AM, only MEDIUM or worse.`

It saves the image list, signer settings, cluster context, allowlist, schedule and threshold, runs the first baseline, shows you what it recorded, and asks you to accept it.

### 2. Run a check

`Check my images now.`

### 3. Read the report

Start with the verdict line. Then read each finding worst first: **what changed**, **why it matters**, and **what to do now**. Each has a severity (CRITICAL, HIGH, MEDIUM, LOW), a status (**CONFIRMED** or **SUSPECTED**) and evidence such as both digests, the added layers and their build steps, and the signer that was expected.

A CONFIRMED tag move means the image changed. It does not by itself mean the new image is malicious: the report says what would settle it (the project's release notes, a matching build log, the maintainers).

### 4. Fix a finding (optional)

Skip this and paste the snippets yourself if you prefer.

1. Read the ready-to-paste snippet: pin by digest, or a Kyverno policy that refuses unsigned images.
2. Say yes to one specific fix if you want the bot to apply it. A yes to one fix is not a yes to the next.
3. The bot shows the plan and what could break, saves a snapshot, applies it, re-runs the check, and shows before and after.

### 5. Daily re-checks

`Re-check my images daily at 8 AM.`

The routine messages only when a finding is new since the last run, at or above your threshold. The cluster routine compares running pods with what was built. Neither routine applies a fix. After a known good release: `Accept this as the baseline.`

### 6. Run the engine yourself

| Command | What it does |
|---|---|
| `digestwatch baseline --list FILE --out baseline.json` | Records digest, platforms, layers, config and signature facts |
| `digestwatch check --baseline baseline.json` | Re-resolves each tag and reports changes |
| `digestwatch cluster --baseline baseline.json` | Compares running pods with the baseline |
| `digestwatch cluster --allowlist allowlist.json` | Compares running pods with a pipeline allowlist (JSON, or `repo@sha256:...` lines) |

`images.txt` has one image per line: `ghcr.io/acme/api:1.4.2 key=cosign.pub`, or `identity=... issuer=...` for keyless signing, with `tlog=skip` for keys used without a transparency log.

```bash
digestwatch baseline --list images.txt --out ~/digestwatch-runs/acme/baseline.json
digestwatch check --baseline ~/digestwatch-runs/acme/baseline.json --out reports --fixes --fail-on HIGH
digestwatch cluster --baseline ~/digestwatch-runs/acme/baseline.json --context prod --namespace api
```

`--out DIR` writes `digestwatch.json`, `.md`, `.txt`, `.sarif` (and `fixes.md` with `--fixes`). Other flags: `--json FILE`, `--sarif FILE`, `--no-cosign`, `--no-context`, `--only-new --previous OLD.json`, `--pods-file FILE`, `--report-untracked`. Exit codes: 0 fine, 2 gate tripped, 3 the tool itself failed.

To rebuild the local demo (needs Docker; uses cosign if installed):

```bash
bash demo/run-demo.sh
```

It starts `registry:2` bound to `127.0.0.1` only, pushes and signs a good image, baselines it, pushes a different image over the same tags, checks, and shows cluster drift on a saved pod listing. It tears the registry down afterwards. Outputs land in `examples/`.

### Known limits

- DigestWatch shows that an image changed, not whether the new image is malicious. A legitimate release looks like a tag move too; the release-pattern context only lowers the grade when the new digest is also a newer version tag.
- The first baseline is trusted as given. If the image was already swapped before you baselined it, DigestWatch cannot know.
- Without `cosign` and a recorded signer, signatures are checked for presence only, not for who made them. Signer identity is only verified through cosign.
- Release-pattern context looks at the 25 newest version tags with HEAD requests. Registries that cannot list tags, or projects that do not publish version tags, get less context.
- Registry auth supports anonymous, basic auth and a static `auth` entry in the Docker config. Docker credential helpers are not read.
- Cluster drift reads `imageID` from `kubectl`. Some runtimes report only a local image id, and those containers are reported as CANNOT COMPARE. Images not in the baseline or allowlist are skipped unless you pass `--report-untracked`.
- Config diffs use the config blob's history; an image built without history gives fewer details on added layers.
- The cluster comparison in the demo ran on a saved, kubectl-shaped pod listing built from the real digests. No cluster was started for it.
- The demo signs with a throwaway local key and no transparency log. Keyless verification and attestations were not exercised in the demo.
