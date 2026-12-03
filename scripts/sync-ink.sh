#!/usr/bin/env bash
# Download the shared black and white stylesheet, its script and fonts into the web UI.
# The copies are vendored unchanged: run this again to pick up a fix, never edit them by hand.
#   bash scripts/sync-ink.sh
set -euo pipefail
base="https://raw.githubusercontent.com/issamYahiaoui/agent-stack/main/site"
web="$(cd "$(dirname "$0")/../web" && pwd)"
get() { curl -fsSL --retry 3 -o "$2" "$base/$1"; }

get ink.css "$web/styles/ink.css"
# Served as a file from this site, loaded in <head> before the body (see app/layout.tsx).
get ink.js "$web/public/ink.js"
for font in outfit-500 outfit-600 dm-sans-400 dm-sans-500 jetbrains-mono-400; do
  get "fonts/$font.woff2" "$web/styles/fonts/$font.woff2"
done
get fonts/OFL.txt "$web/styles/fonts/OFL.txt"
echo "ink.css, ink.js and fonts updated in $web"
