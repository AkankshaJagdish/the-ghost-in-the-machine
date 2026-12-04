#!/bin/sh
# End-to-end check of the production compose stack: build, start, readiness, networking, API
# routes through the frontend proxy, Postgres rows, Playwright smoke tests, persistence across
# a restart, and the per-client rate limit. Never prints secrets.
#
# Usage, from the repo root with a .env file:
#   scripts/compose_smoke.sh                      # docker compose
#   COMPOSE="podman-compose" scripts/compose_smoke.sh
# Optional: CHROME_PATH=/path/to/chrome (else Playwright's own browser), SKIP_E2E=1.
# Removes containers and the ghost_pgdata volume at the end (KEEP=1 keeps the stack running).
set -u
FAIL=0
COMPOSE="${COMPOSE:-docker compose} -p ghost"
FRONT=http://127.0.0.1:3000
BACK=http://127.0.0.1:8000
step() { echo; echo "===== $*"; }
svc() { $COMPOSE exec -T "$@"; }

step "build"
$COMPOSE build >/dev/null 2>&1 || { echo "build failed"; exit 1; }
echo "build ok"
step "up"
$COMPOSE up -d >/dev/null 2>&1
for _ in $(seq 1 90); do curl -sf $BACK/api/health >/dev/null && curl -sf $FRONT/ >/dev/null && break; sleep 2; done
curl -sf $FRONT/ >/dev/null || { echo "stack not up"; $COMPOSE ps; $COMPOSE logs --tail 30; exit 1; }
$COMPOSE ps

step "health and readiness (anonymous on loopback, detail through the proxy that holds the secret)"
curl -s -w ' %{http_code}\n' $BACK/api/health
echo "anonymous backend /api/ready: $(curl -s $BACK/api/ready)"
READY=$(curl -s $FRONT/api/ready); echo "$READY"
echo "$READY" | python3 -c 'import sys,json;d=json.load(sys.stdin);assert d["detector"]=="onnx" and d["detector_loaded"] is True,d;print("ready reports detector onnx: ok")' || { echo "FAIL: backend is not running the onnx detector"; FAIL=1; }

step "networking"
svc frontend wget -qO- http://backend:8000/api/health; echo " <- frontend container to backend:8000"
svc backend python -c "import socket;socket.create_connection(('db',5432),3);print('backend to db:5432 ok')"
echo "db published ports (expect none): '$($COMPOSE port db 5432 2>/dev/null)'"

step "API routes through the frontend proxy"
curl -s -w ' %{http_code}\n' $FRONT/api/health
curl -s -o /dev/null -w 'GET /api/ready (allowlisted): %{http_code}\n' $FRONT/api/ready
curl -s -o /dev/null -w 'GET /api/openapi.json (not proxied): %{http_code}\n' $FRONT/api/openapi.json
curl -s -w ' %{http_code}\n' -F "file=@README.md;type=image/png" $FRONT/api/haunt
SID=$(curl -s -X POST $FRONT/api/haunt/default | python3 -c 'import sys,json;print(json.load(sys.stdin)["scene_id"])')
echo "created scene $SID"
curl -s -o /dev/null -w "GET /api/scenes/$SID: %{http_code}\n" $FRONT/api/scenes/$SID
curl -s -o /dev/null -w 'GET /api/scenes/missing: %{http_code}\n' $FRONT/api/scenes/missing

step "real detector through the frontend proxy (fixtures: backend/tests/fixtures, CC0)"
photo() { curl -s -F "file=@backend/tests/fixtures/$1;type=image/jpeg" $FRONT/api/haunt | python3 -c 'import sys,json;d=json.load(sys.stdin);print(d["fallbacks"]["vision"], sorted({o["label"] for o in d["objects"]}))'; }
D=$(photo dining_room.jpg); K=$(photo kitchen.jpg)
echo "dining_room.jpg: $D"
echo "kitchen.jpg:     $K"
case "$D" in "False ["*) echo "dining_room: real onnx detections ok" ;; *) echo "FAIL: dining_room should not be a fallback"; FAIL=1 ;; esac
case "$K" in "True ["*) echo "kitchen: default room flagged as fallback ok" ;; *) echo "FAIL: kitchen should be flagged as fallback"; FAIL=1 ;; esac
[ "$D" != "$K" ] || { echo "FAIL: two photos gave identical objects"; FAIL=1; }

step "Postgres: alembic version, scenes, stories"
svc db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "select version_num from alembic_version; select count(*) from scenes; select count(*) from stories;"'

if [ "${SKIP_E2E:-0}" != "1" ]; then
  step "Playwright smoke tests against the compose frontend"
  (cd frontend && E2E_BASE_URL=$FRONT npx playwright test 2>&1 | tail -14)
fi

step "persistence across down/up (volume kept)"
$COMPOSE down >/dev/null 2>&1
$COMPOSE up -d >/dev/null 2>&1
for _ in $(seq 1 90); do curl -sf $FRONT/api/health >/dev/null && break; sleep 2; done
curl -s -o /dev/null -w "after restart GET /api/scenes/$SID: %{http_code}\n" $FRONT/api/scenes/$SID

step "per-client rate limit through the proxy (RATE_LIMIT_PER_MINUTE, default 20)"
for _ in $(seq 1 22); do curl -s -o /dev/null -w '%{http_code} ' -X POST $FRONT/api/haunt/default; done; echo

if [ "${KEEP:-0}" != "1" ]; then
  step "teardown"
  $COMPOSE down -v >/dev/null 2>&1 && echo "removed containers and volume"
fi
[ "$FAIL" = 0 ] || { echo "SMOKE FAILED"; exit 1; }
