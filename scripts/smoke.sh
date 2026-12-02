#!/usr/bin/env bash
# Smoke-test a deployed API and web UI. Usage: scripts/smoke.sh API_URL WEB_URL
set -euo pipefail
api="${1:?API URL}"
web="${2:?web URL}"

retry() { for _ in $(seq 1 30); do if "$@"; then return 0; fi; sleep 5; done; return 1; }

echo "API health"
retry curl -fsS "$api/health" | grep -q '"ok"'
echo "API runs a task end to end"
run_id=$(curl -fsS -X POST "$api/runs" -H 'content-type: application/json' \
  -d '{"harness":"baseline","task_id":"calc-arithmetic"}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
for _ in $(seq 1 30); do
  status=$(curl -fsS "$api/runs/$run_id" | python3 -c 'import json,sys; r=json.load(sys.stdin); print(r["status"], r["passed"])')
  [ "$status" = "finished True" ] && break
  sleep 2
done
[ "$status" = "finished True" ] || { echo "run did not pass: $status"; exit 1; }
echo "API leaderboard"
curl -fsS "$api/leaderboard" | grep -q baseline
echo "Web UI pages"
for page in / /compare /leaderboard; do
  retry curl -fsS "$web$page" -o /dev/null
done
curl -fsS "$web/" | grep -q "Shootout"
echo "smoke test passed"
