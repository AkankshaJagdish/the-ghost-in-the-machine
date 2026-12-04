#!/usr/bin/env bash
# Live checks against a deployed public frontend URL. Usage: scripts/verify_live.sh https://<frontend>.onrender.com
# EXPECT_LLM=1 makes a non-LLM narrative a failure. SKIP_RATE=1 skips the rate-limit probe.
# Never prints secrets: it needs none, it only talks to the public frontend.
# NOT run against a real deployment yet (no Render account was available when this was written).
set -u
BASE="${1:?usage: verify_live.sh <frontend-url>}"
BASE="${BASE%/}"
fail=0
bad() { echo "FAIL: $*"; fail=1; }

echo "== GET /healthz (frontend liveness)"
code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 60 "$BASE/healthz")
[ "$code" = 200 ] && echo "ok" || bad "healthz returned $code"

echo "== GET /api/ready (proxied to backend)"
ready=$(curl -s --max-time 60 "$BASE/api/ready"); echo "$ready"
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
echo "Manual: confirm the backend has no public URL (Render dashboard shows a private service) and that its internal host name does not resolve from outside."
[ "$fail" = 0 ] && echo "ALL CHECKS PASSED" || echo "SOME CHECKS FAILED"
exit "$fail"
