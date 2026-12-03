#!/usr/bin/env bash
# Start the API and the web UI locally, then drive the playground with Playwright
# (web/e2e/playground.ts), then measure alignment and spacing on every page
# (web/e2e/layout.ts). Needs uv, pnpm and Playwright's Chromium.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d)"
# Each server runs in its own process group, so stopping it also stops what pnpm and uv
# started under it; otherwise next-server outlives the script and keeps port 3000.
stop() { [ -n "${1:-}" ] && kill -- "-$1" 2>/dev/null || true; }
cleanup() { stop "${api_pid:-}"; stop "${web_pid:-}"; rm -rf "$work"; }
trap cleanup EXIT
fail() { echo "$1"; tail -n 40 "$work"/*.log; exit 1; }

cd "$root"
export SHOOTOUT_DATABASE_URL="sqlite+aiosqlite:///$work/playground.db"
# The deployed delay, so the run streams the way a visitor sees it.
SHOOTOUT_MODEL_DELAY_S=0.4 setsid uv run shootout serve --port 8000 --migrate >"$work/api.log" 2>&1 &
api_pid=$!
for _ in $(seq 1 60); do curl -fsS http://localhost:8000/health -o /dev/null 2>/dev/null && break; sleep 1; done
curl -fsS http://localhost:8000/health -o /dev/null || fail "the API did not start"

cd web
NEXT_PUBLIC_API_URL=http://localhost:8000 pnpm build >"$work/build.log" 2>&1 || fail "web build failed"
NEXT_PUBLIC_API_URL=http://localhost:8000 setsid pnpm start -p 3000 >"$work/web.log" 2>&1 &
web_pid=$!
for _ in $(seq 1 60); do curl -fsS http://localhost:3000/ -o /dev/null 2>/dev/null && break; sleep 1; done
WEB_URL=http://localhost:3000 pnpm playground:e2e || fail "playground test failed"
WEB_URL=http://localhost:3000 pnpm layout:check || fail "layout check failed"
