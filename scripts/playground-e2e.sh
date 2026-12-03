#!/usr/bin/env bash
# Start the API and the web UI locally, then drive the playground with Playwright
# (web/e2e/playground.ts). Needs uv, pnpm and Playwright's Chromium.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d)"
cleanup() { kill "${api_pid:-}" "${web_pid:-}" 2>/dev/null || true; rm -rf "$work"; }
trap cleanup EXIT
fail() { echo "$1"; tail -n 40 "$work"/*.log; exit 1; }

cd "$root"
export SHOOTOUT_DATABASE_URL="sqlite+aiosqlite:///$work/playground.db"
# The deployed delay, so the run streams the way a visitor sees it.
SHOOTOUT_MODEL_DELAY_S=0.4 uv run shootout serve --port 8000 --migrate >"$work/api.log" 2>&1 &
api_pid=$!
for _ in $(seq 1 60); do curl -fsS http://localhost:8000/health -o /dev/null 2>/dev/null && break; sleep 1; done
curl -fsS http://localhost:8000/health -o /dev/null || fail "the API did not start"

cd web
NEXT_PUBLIC_API_URL=http://localhost:8000 pnpm build >"$work/build.log" 2>&1 || fail "web build failed"
NEXT_PUBLIC_API_URL=http://localhost:8000 pnpm start -p 3000 >"$work/web.log" 2>&1 &
web_pid=$!
for _ in $(seq 1 60); do curl -fsS http://localhost:3000/ -o /dev/null 2>/dev/null && break; sleep 1; done
WEB_URL=http://localhost:3000 pnpm playground:e2e || fail "playground test failed"
