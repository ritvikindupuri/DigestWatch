#!/usr/bin/env bash
# Local, harmless demo. Needs docker and python3; uses cosign if installed.
# A registry:2 container is bound to 127.0.0.1 ONLY. Nothing is exposed to the internet. Torn down at the end.
set -euo pipefail
cd "$(dirname "$0")/.."
PORT=${PORT:-5055}
REG=127.0.0.1:$PORT
OUT=examples
WORK=$(mktemp -d)
DW="python3 -m digestwatch"
mkdir -p "$OUT"
cleanup() { docker rm -f digestwatch-demo-registry >/dev/null 2>&1 || true; rm -rf "$WORK"; }
trap cleanup EXIT

say() { echo; echo "=== $*"; }
say "Start a local registry on $REG (loopback only)"
docker rm -f digestwatch-demo-registry >/dev/null 2>&1 || true
docker run -d --name digestwatch-demo-registry -p 127.0.0.1:$PORT:5000 registry:2 >/dev/null
for i in $(seq 1 30); do curl -sf "http://$REG/v2/" >/dev/null && break; sleep 0.5; done

say "Build and push the GOOD image as $REG/demo/app:1.0.0 (and :latest)"
mkdir -p "$WORK/good" "$WORK/bad"
cat > "$WORK/good/Dockerfile" <<'D'
FROM alpine:3.20
RUN echo "app v1.0.0" > /app.txt
ENV APP_MODE=production
ENTRYPOINT ["/bin/cat", "/app.txt"]
D
docker build -q -t $REG/demo/app:1.0.0 "$WORK/good" >/dev/null 2>&1
docker tag $REG/demo/app:1.0.0 $REG/demo/app:latest
docker push -q $REG/demo/app:1.0.0 >/dev/null
docker push -q $REG/demo/app:latest >/dev/null

SIGN=0
if command -v cosign >/dev/null 2>&1; then
  say "Sign the good image with a throwaway local cosign key (no tlog, key deleted at the end)"
  ( cd "$WORK" && COSIGN_PASSWORD="" cosign generate-key-pair >/dev/null 2>&1 )
  GOOD_DIGEST=$(docker inspect --format '{{index .RepoDigests 0}}' $REG/demo/app:1.0.0)
  COSIGN_PASSWORD="" cosign sign --yes --key "$WORK/cosign.key" --use-signing-config=false --tlog-upload=false \
    --new-bundle-format=false --allow-insecure-registry "$GOOD_DIGEST" >/dev/null 2>&1 && SIGN=1 || true
  cp "$WORK/cosign.pub" "$OUT/demo-cosign.pub"
fi
echo "signed: $SIGN"

say "BASELINE the good images"
if [ "$SIGN" = 1 ]; then
  $DW baseline --image $REG/demo/app:1.0.0 --image $REG/demo/app:latest \
      --cosign-key "$OUT/demo-cosign.pub" --tlog-skip --out "$OUT/baseline.json"
else
  $DW baseline --image $REG/demo/app:1.0.0 --image $REG/demo/app:latest --out "$OUT/baseline.json"
fi

say "CHECK right away: nothing should have changed"
$DW check --baseline "$OUT/baseline.json" --out "$OUT/check-clean" || true

say "TAMPER: build a different image and push it over the same tags (1.0.0 and latest)"
cat > "$WORK/bad/Dockerfile" <<'D'
FROM alpine:3.20
RUN echo "app v1.0.0" > /app.txt
RUN echo "# demo stand-in for a trojaned layer: harmless marker file" > /opt-backdoor.txt
ENV APP_MODE=production LD_PRELOAD=/opt-backdoor.txt
ENTRYPOINT ["/bin/sh", "-c", "cat /app.txt; cat /opt-backdoor.txt"]
D
docker build -q -t $REG/demo/app:1.0.0 "$WORK/bad" >/dev/null 2>&1
docker tag $REG/demo/app:1.0.0 $REG/demo/app:latest
docker push -q $REG/demo/app:1.0.0 >/dev/null
docker push -q $REG/demo/app:latest >/dev/null
DOCKER_BAD_DIGEST=$(docker inspect --format '{{index .RepoDigests 0}}' $REG/demo/app:1.0.0 | cut -d@ -f2)

say "CHECK again: expect TAG MOVED, NEW LAYERS and the rest"
set +e
$DW check --baseline "$OUT/baseline.json" --fixes --fail-on HIGH --out "$OUT/check-tampered"
echo "exit code: $?"
set -e

say "CLUSTER drift: a kubectl-shaped pod listing built from the real digests (synthetic: no cluster was started)"
python3 demo/make_pods.py "$OUT/baseline.json" "$REG/demo/app:1.0.0" "$DOCKER_BAD_DIGEST" > "$OUT/pods-synthetic.json"
set +e
$DW cluster --baseline "$OUT/baseline.json" --pods-file "$OUT/pods-synthetic.json" --out "$OUT/cluster-drift"
echo "exit code: $?"
