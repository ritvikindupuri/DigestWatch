#!/usr/bin/env bash
# Driver for the demo video (docs/demo.mp4). Every command shown is really executed;
# only the typing animation is simulated. Local registry on 127.0.0.1 only.
#   python3 -m venv /tmp/dw-venv && /tmp/dw-venv/bin/pip install -q .
#   DW_BIN=/tmp/dw-venv/bin asciinema rec --overwrite --cols 132 --rows 30 \
#     -c "bash demo/record-demo.sh" /tmp/digestwatch-demo.cast
#   agg --font-family "JetBrains Mono" --font-size 17 --line-height 1.35 --theme monokai \
#     --fps-cap 30 --idle-time-limit 13 --last-frame-duration 6 --no-loop \
#     /tmp/digestwatch-demo.cast /tmp/digestwatch-demo.gif
#   ffmpeg -y -i /tmp/digestwatch-demo.gif -movflags +faststart -pix_fmt yuv420p \
#     -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2" -c:v libx264 -crf 20 docs/demo.mp4
# Do not commit the intermediate GIF; the README links only the MP4.
set -u
cd "$(dirname "$0")/.."
ROOT=$(pwd)
PORT=${PORT:-5055}
REG=127.0.0.1:$PORT
OUT="$ROOT/examples"
WORK=$(mktemp -d /tmp/dw-video.XXXX)
if [ -n "${DW_BIN:-}" ]; then export PATH="$DW_BIN:$PATH"; fi
command -v digestwatch >/dev/null || { echo "digestwatch not on PATH (set DW_BIN)" >&2; exit 1; }

cleanup() {
  docker rm -f digestwatch-demo-registry >/dev/null 2>&1 || true
  rm -rf "$WORK"
}
trap cleanup EXIT

B=$'\033[1m'; D=$'\033[2m'; Y=$'\033[1;33m'; C=$'\033[1;36m'; G=$'\033[1;32m'; Z=$'\033[0m'
say()  { printf '%s# %s%s\n' "$Y" "$1" "$Z"; }
typ()  { printf '%s$ %s' "$G" "$Z"; local s="$1" i; for ((i=0;i<${#s};i++)); do printf '%s' "${s:i:1}"; sleep 0.018; done; printf '\n'; sleep 0.3; }
run()  { typ "$1"; eval "$1"; }
cls()  { printf '\033[2J\033[H'; }
card() { cls; local n=$1; shift; printf '\n%.0s' $(seq 1 "$n"); for l in "$@"; do printf '%s\n' "$l"; done; }

mkdir -p "$OUT" "$WORK/good" "$WORK/bad"

# (a) title
card 4 "   ${B}${C}DigestWatch${Z}" "" \
  "   Is the image behind this name still the one we trusted?" "" \
  "   ${D}A Grok Bot plus an engine that watches trusted tags${Z}" \
  "   ${D}for swaps, lost signatures and new layers.${Z}" "" \
  "   ${D}Everything on screen is the real tool, against a local${Z}" \
  "   ${D}registry bound to 127.0.0.1 only. Nothing is exposed${Z}" \
  "   ${D}to the internet.${Z}"
sleep 5.5

# (b) baseline
cls
say "1/4  Start a local registry, push a signed 'good' image, and record a baseline"
typ "docker run -d --name digestwatch-demo-registry -p 127.0.0.1:$PORT:5000 registry:2"
docker rm -f digestwatch-demo-registry >/dev/null 2>&1 || true
docker run -d --name digestwatch-demo-registry -p 127.0.0.1:$PORT:5000 registry:2 >/dev/null
for i in $(seq 1 30); do curl -sf "http://$REG/v2/" >/dev/null && break; sleep 0.2; done
echo "registry is up on $REG (loopback only)"
sleep 0.8

cat > "$WORK/good/Dockerfile" <<'D'
FROM alpine:3.20
RUN echo "app v1.0.0" > /app.txt
ENV APP_MODE=production
ENTRYPOINT ["/bin/cat", "/app.txt"]
D
run "docker build -q -t $REG/demo/app:1.0.0 $WORK/good && docker tag $REG/demo/app:1.0.0 $REG/demo/app:latest && docker push -q $REG/demo/app:1.0.0 && docker push -q $REG/demo/app:latest" 2>/dev/null
sleep 0.6

if command -v cosign >/dev/null 2>&1; then
  say "Sign it with a throwaway local cosign key (no transparency log; the private key is deleted at the end)"
  typ "cosign generate-key-pair && cosign sign --key cosign.key $REG/demo/app:1.0.0"
  ( cd "$WORK" && COSIGN_PASSWORD="" cosign generate-key-pair >/dev/null 2>&1 )
  GOOD_DIGEST=$(docker inspect --format '{{index .RepoDigests 0}}' $REG/demo/app:1.0.0)
  COSIGN_PASSWORD="" cosign sign --yes --key "$WORK/cosign.key" --use-signing-config=false --tlog-upload=false \
    --new-bundle-format=false --allow-insecure-registry "$GOOD_DIGEST" >/dev/null 2>&1
  cp "$WORK/cosign.pub" "$OUT/demo-cosign.pub"
  echo "signed $GOOD_DIGEST"
  sleep 0.8
  typ "digestwatch baseline --image $REG/demo/app:1.0.0 --image $REG/demo/app:latest --cosign-key examples/demo-cosign.pub --tlog-skip --out examples/baseline.json"
  digestwatch baseline --image $REG/demo/app:1.0.0 --image $REG/demo/app:latest \
      --cosign-key "$OUT/demo-cosign.pub" --tlog-skip --out "$OUT/baseline.json"
else
  typ "digestwatch baseline --image $REG/demo/app:1.0.0 --image $REG/demo/app:latest --out examples/baseline.json"
  digestwatch baseline --image $REG/demo/app:1.0.0 --image $REG/demo/app:latest --out "$OUT/baseline.json"
fi
sleep 5

# (c) clean check
cls
say "2/4  Re-check immediately: nothing should have changed"
typ "digestwatch check --baseline examples/baseline.json --out examples/check-clean"
digestwatch check --baseline "$OUT/baseline.json" --out "$OUT/check-clean" || true
sleep 6

# (d) tamper
cls
say "3/4  Tamper: push a different, unsigned image over the same tags (1.0.0 and latest)"
cat > "$WORK/bad/Dockerfile" <<'D'
FROM alpine:3.20
RUN echo "app v1.0.0" > /app.txt
RUN echo "# demo stand-in for a trojaned layer: harmless marker file" > /opt-backdoor.txt
ENV APP_MODE=production LD_PRELOAD=/opt-backdoor.txt
ENTRYPOINT ["/bin/sh", "-c", "cat /app.txt; cat /opt-backdoor.txt"]
D
run "docker build -q -t $REG/demo/app:1.0.0 $WORK/bad && docker tag $REG/demo/app:1.0.0 $REG/demo/app:latest && docker push -q $REG/demo/app:1.0.0 && docker push -q $REG/demo/app:latest" 2>/dev/null
sleep 1
say "Check again, with --fixes and a CI gate of --fail-on HIGH"
typ "digestwatch check --baseline examples/baseline.json --fixes --fail-on HIGH --out examples/check-tampered"
set +e
digestwatch check --baseline "$OUT/baseline.json" --fixes --fail-on HIGH --out "$OUT/check-tampered"
EC=$?
set -e
# The full report is long; show the headline and the CRITICAL findings first.
sleep 2
cls
say "The same report, from the top: 10 CONFIRMED findings, worst CRITICAL"
typ "sed -n '1,22p' examples/check-tampered/digestwatch.txt"
sed -n '1,22p' "$OUT/check-tampered/digestwatch.txt"
sleep 12

cls
say "New layers, a different start command, and a new environment variable (LD_PRELOAD)"
typ "sed -n '32,45p' examples/check-tampered/digestwatch.txt"
sed -n '32,45p' "$OUT/check-tampered/digestwatch.txt"
sleep 11

cls
say "The CI gate: --fail-on HIGH"
printf '%s$ %s' "$G" "$Z"; echo "echo \"exit code: \$?\""
echo "exit code: $EC"
sleep 5.5

# (e) fixes
cls
say "4/4  Ready-to-paste fixes (nothing is applied): pin by digest, and a Kyverno policy"
typ "sed -n '1,22p' examples/check-tampered/fixes.md"
sed -n '1,22p' "$OUT/check-tampered/fixes.md"
sleep 11

# (f) end
card 4 "   ${B}${C}DigestWatch${Z}" "" \
  "   ${B}github.com/ritvikindupuri/DigestWatch${Z}" "" \
  "   10 findings, all CONFIRMED.  Worst: CRITICAL." \
  "   CI gate (--fail-on HIGH): ${B}exit code 2${Z}." "" \
  "   ${D}Rebuild this run with  bash demo/run-demo.sh${Z}"
sleep 6.5
