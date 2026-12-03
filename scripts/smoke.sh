#!/usr/bin/env bash
# Smoke-test a deployed API and web UI. Usage: scripts/smoke.sh API_URL WEB_URL
# With SMOKE_VERSION set, it first waits until the API reports that version: Cloudflare rolls a
# new container image out after `wrangler deploy` returns, so the old one may still be serving.
# With SMOKE_RESTART=1 and SHOOTOUT_OPS_TOKEN set, it also restarts the API container and checks
# that the run it started is still there, i.e. runs live in Postgres, not inside the container.
set -euo pipefail
api="${1:?API URL}"
web="${2:?web URL}"

retry() { for _ in $(seq 1 30); do if "$@"; then return 0; fi; sleep 5; done; return 1; }

echo "API health"
retry curl -fsS "$api/health" | grep -q '"ok"'
if [ -n "${SMOKE_VERSION:-}" ]; then
  echo "API serves version $SMOKE_VERSION"
  serving() { curl -fsS "$api/health" 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin).get("version", "unknown"))' 2>/dev/null; }
  for _ in $(seq 1 60); do
    now=$(serving || true)
    [ "$now" = "$SMOKE_VERSION" ] && break
    sleep 10
  done
  [ "$now" = "$SMOKE_VERSION" ] || { echo "the API still serves version ${now:-none} after 10 minutes"; exit 1; }
fi
echo "API runs a task end to end"
# Retried: right after a deploy the previous container can still answer, and reject the new request.
start_run() {
  run_id=$(curl -fsS -X POST "$api/runs" -H 'content-type: application/json' \
    -d '{"harness":"baseline","task_id":"calc-arithmetic","model":"scripted"}' |
    python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])' 2>/dev/null)
}
retry start_run
for _ in $(seq 1 30); do
  status=$(curl -fsS "$api/runs/$run_id" | python3 -c 'import json,sys; r=json.load(sys.stdin); print(r["status"], r["passed"])')
  [ "$status" = "finished True" ] && break
  sleep 2
done
[ "$status" = "finished True" ] || { echo "run did not pass: $status"; exit 1; }
if [ "${SMOKE_RESTART:-}" = "1" ]; then
  echo "API keeps runs across a container restart"
  instance() { curl -fsS "$api/health" 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin)["instance"])' 2>/dev/null; }
  before=$(instance)
  curl -fsS -X POST "$api/_ops/restart" -H "authorization: Bearer ${SHOOTOUT_OPS_TOKEN:?}" -o /dev/null
  restarted() { now=$(instance) && [ "$now" != "$before" ]; }
  retry restarted || { echo "the container did not restart"; exit 1; }
  after=$(curl -fsS "$api/runs/$run_id" | python3 -c 'import json,sys; r=json.load(sys.stdin); print(r["status"], r["passed"])')
  [ "$after" = "finished True" ] || { echo "run lost in the restart: $after"; exit 1; }
fi
echo "API leaderboard"
curl -fsS "$api/leaderboard" | grep -q baseline
echo "Web UI pages"
for page in / /compare /leaderboard; do
  retry curl -fsS "$web$page" -o /dev/null
done
curl -fsS "$web/" | grep -q "Shootout"
echo "Web UI home page is the playground"
curl -fsS "$web/" | grep -q "Playground"
echo "API rejects an oversized body"
big=$(python3 -c 'print("{\"harness\":\"" + "a" * 8000 + "\"}")')
code=$(curl -sS -o /dev/null -w '%{http_code}' -X POST "$api/runs" -H 'content-type: application/json' -d "$big")
[ "$code" = "413" ] || { echo "expected 413 for an oversized body, got $code"; exit 1; }
echo "smoke test passed"
