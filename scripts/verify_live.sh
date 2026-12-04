#!/usr/bin/env bash
# Live checks against a deployed frontend and, in the free topology, its public backend.
# Usage: scripts/verify_live.sh https://<frontend>.onrender.com [https://<backend>.onrender.com]
# The backend URL may also come from BACKEND_URL. With it set, the script checks that the backend refuses API
# calls that lack the shared secret. EXPECT_LLM=1 makes a non-LLM narrative a failure. SKIP_RATE=1 skips the
# rate-limit probe. Never prints secrets: it needs none, it only talks to the public URLs.
# Free services sleep after 15 minutes idle, so the first request can take about a minute (timeouts below).
# NOT run against a real deployment yet (no Render account was available when this was written).
set -u
BASE="${1:?usage: verify_live.sh <frontend-url>}"
BASE="${BASE%/}"
BACK="${2:-${BACKEND_URL:-}}"
BACK="${BACK%/}"
fail=0
bad() { echo "FAIL: $*"; fail=1; }

echo "== GET /healthz (frontend liveness)"
code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 180 "$BASE/healthz")
[ "$code" = 200 ] && echo "ok" || bad "healthz returned $code"

echo "== GET /api/ready (proxied to backend)"
ready=$(curl -s --max-time 240 "$BASE/api/ready"); echo "$ready"
python3 - "$ready" <<'PY' || fail=1
import json, sys
try:
    d = json.loads(sys.argv[1])
except ValueError:
    print("FAIL: /api/ready is not JSON"); sys.exit(1)
ok = d.get("status") == "ready" and d.get("detector_loaded") is True
print("detector:", d.get("detector"), "loaded:", d.get("detector_loaded"), "strict:", d.get("strict"))
if not ok:
    print("FAIL: backend not ready or detector not loaded"); sys.exit(1)
PY

echo "== POST /api/haunt/default (narrative provider)"
resp=$(curl -s --max-time 120 -X POST "$BASE/api/haunt/default")
python3 - "$resp" "${EXPECT_LLM:-0}" <<'PY' || fail=1
import json, sys
try:
    d = json.loads(sys.argv[1])
    n = d["story"]
except (ValueError, KeyError, TypeError):
    print("FAIL: unexpected haunt response"); sys.exit(1)
print("provider:", n.get("provider"), "fallback:", n.get("fallback"))
if sys.argv[2] == "1" and not (n.get("provider") == "llm" and n.get("fallback") is False):
    print("FAIL: EXPECT_LLM=1 but narrative is not from the LLM"); sys.exit(1)
PY

if [ "${SKIP_RATE:-0}" != 1 ]; then
  echo "== rate limit with spoofed X-Forwarded-For (25 POSTs, per-client limit 20/min)"
  first429=""
  for i in $(seq 1 25); do
    c=$(curl -s -o /dev/null -w '%{http_code}' --max-time 120 -X POST \
        -H "X-Forwarded-For: 10.$((i / 250)).$((i % 250)).$i" "$BASE/api/haunt/default")
    if [ "$c" = 429 ] && [ -z "$first429" ]; then first429=$i; fi
  done
  if [ -n "$first429" ] && [ "$first429" -le 22 ]; then
    echo "ok: first 429 at request $first429 (spoofed header did not create new buckets)"
  else
    bad "no 429 by request 22 (first 429: ${first429:-none}). Spoofed X-Forwarded-For may choose the bucket: check TRUSTED_PROXY_HOPS. The global limit (GLOBAL_RATE_LIMIT_PER_MINUTE) still caps total load. Earlier requests in the same minute count, so wait a minute and retry before concluding."
  fi
fi
if [ -n "$BACK" ]; then
  echo "== public backend $BACK refuses callers without the shared secret"
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 240 "$BACK/api/health")
  [ "$code" = 200 ] && echo "ok: GET /api/health 200" || bad "backend /api/health returned $code"
  for req in "POST /api/haunt/default" "POST /api/haunt" "GET /api/scenes/abc"; do
    code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 60 -X "${req%% *}" "$BACK${req#* }")
    [ "$code" = 403 ] && echo "ok: $req without secret -> 403" || bad "$req without secret returned $code (expected 403)"
  done
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 60 -H "x-ghost-proxy-token: wrong" -X POST "$BACK/api/haunt/default")
  [ "$code" = 403 ] && echo "ok: wrong secret -> 403" || bad "wrong secret returned $code (expected 403)"
  for p in /docs /openapi.json; do
    code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 60 "$BACK$p")
    [ "$code" = 404 ] && echo "ok: $p hidden (404)" || bad "$p returned $code (expected 404)"
  done
  bready=$(curl -s --max-time 60 "$BACK/api/ready")
  python3 - "$bready" <<'PY' || fail=1
import json, sys
try:
    d = json.loads(sys.argv[1])
except ValueError:
    print("FAIL: backend /api/ready is not JSON"); sys.exit(1)
extra = set(d) - {"status"}
print("anonymous /api/ready keys:", sorted(d))
if extra:
    print("FAIL: anonymous /api/ready reveals", sorted(extra)); sys.exit(1)
PY
else
  echo "(no backend URL given: skipping the direct-backend checks. Pass it as the second argument or BACKEND_URL.)"
fi
echo "Not checked here: the frontend's TRUSTED_PROXY_HOPS value against Render's real X-Forwarded-For (see docs/DEPLOYMENT.md)."
[ "$fail" = 0 ] && echo "ALL CHECKS PASSED" || echo "SOME CHECKS FAILED"
exit "$fail"
