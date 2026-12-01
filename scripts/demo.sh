#!/usr/bin/env bash
# Regenerate the README demo (assets/demo.gif, assets/demo.png) and the walkthrough video
# (docs/walkthrough.mp4) from the committed Playwright scripts in web/demo/. STANDARDS 4.15.
# Needs uv, pnpm, ffmpeg and Playwright's Chromium.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d)"
cleanup() { kill "${api_pid:-}" "${web_pid:-}" 2>/dev/null || true; rm -rf "$work"; }
trap cleanup EXIT

cd "$root"
export SHOOTOUT_DATABASE_URL="sqlite+aiosqlite:///$work/demo.db"
# Seed the leaderboard so the demo shows all five harnesses.
uv run shootout db upgrade >/dev/null
uv run shootout run --store >/dev/null
SHOOTOUT_MODEL_DELAY_S=0.4 uv run shootout serve --port 8000 >"$work/api.log" 2>&1 &
api_pid=$!
for _ in $(seq 1 60); do curl -fsS http://localhost:8000/health -o /dev/null 2>/dev/null && break; sleep 1; done

cd web
NEXT_PUBLIC_API_URL=http://localhost:8000 pnpm build >"$work/build.log"
NEXT_PUBLIC_API_URL=http://localhost:8000 pnpm start -p 3000 >"$work/web.log" 2>&1 &
web_pid=$!
for _ in $(seq 1 60); do curl -fsS http://localhost:3000/ -o /dev/null 2>/dev/null && break; sleep 1; done
pnpm demo
pnpm demo:walkthrough
cd "$root"

out=web/demo/out
# Short demo: under 30 s and under 5 MB, as a GIF with a palette pass, plus a still.
ffmpeg -y -loglevel error -t 28 -i "$out/demo.webm" \
  -vf "fps=8,scale=860:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4" \
  assets/demo.gif
cp "$out/run.png" assets/demo.png
# Walkthrough: H.264 MP4 that plays in browsers and on GitHub.
ffmpeg -y -loglevel error -i "$out/walkthrough.webm" -c:v libx264 -pix_fmt yuv420p -crf 26 \
  -movflags +faststart docs/walkthrough.mp4
ls -la assets/demo.gif assets/demo.png docs/walkthrough.mp4
