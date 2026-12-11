#!/usr/bin/env bash
# Record the suite's model traffic with Tape (llm-replay-proxy), then replay it with no key.
#
#   bash scripts/tapes.sh record   # every harness, every task, through a recording proxy
#   bash scripts/tapes.sh replay   # the same runs against the tapes in tapes/, no network
#
# Needs `tape` on PATH (a release binary, or the GitHub Action). Recording uses the keyless
# scripted model served over HTTP unless TAPE_UPSTREAM names a real provider, for example
# TAPE_UPSTREAM=https://api.openai.com with SHOOTOUT_MODEL_NAME and SHOOTOUT_MODEL_API_KEY.
# The key goes to the provider through the proxy and never into a tape.
#
# When TAPE_URL is set, a proxy is already running there in the right mode (the action starts
# one) and the script uses it. tapes/redact.txt holds the rules that hide what changes from
# run to run (a temporary directory, the date), applied alike when recording and replaying.
set -euo pipefail
cd "$(dirname "$0")/.."

mode="${1:?usage: scripts/tapes.sh record|replay}"
tapes="${TAPE_TAPES:-tapes}"
results="$tapes/results.txt"
fake_port=8790
TAPE_REDACT="$(cat "$tapes/redact.txt")"
export TAPE_REDACT

pids=()
cleanup() {
  for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done
  wait 2>/dev/null || true
}
trap cleanup EXIT

wait_for() { # until something answers HTTP at $1
  for _ in $(seq 150); do
    curl -s -o /dev/null "$1" && return 0
    sleep 0.2
  done
  echo "tapes: nothing answers at $1" >&2
  return 1
}

start_proxy() { # mode [upstream]; sets url
  if [ -n "${TAPE_URL:-}" ]; then
    url="$TAPE_URL"
    return
  fi
  url="http://127.0.0.1:${TAPE_PORT:-8787}"
  tape serve --mode "$1" ${2:+--upstream "$2"} --tapes "$tapes" \
    --listen "${url#http://}" >"${TMPDIR:-/tmp}/tape.log" 2>&1 &
  pids+=($!)
  wait_for "$url/__tape/health"
}

run_suite() { # base URL of the proxy; prints the report, writes the summary to $1
  local out="$1" status=0
  SHOOTOUT_MODEL=openai-compatible SHOOTOUT_MODEL_BASE_URL="$url/v1" \
    uv run shootout run --harness all --task all >"$out.log" || status=$?
  cat "$out.log"
  # One line per run without the wall time, which is the only column replay may change.
  awk '$3 == "pass" || $3 == "FAIL" { $NF = ""; sub(/ $/, ""); print }' "$out.log" >"$out"
  return "$status"
}

case "$mode" in
  record)
    upstream="${TAPE_UPSTREAM:-}"
    if [ -z "$upstream" ]; then
      uv run python -m tests.openai_fake --port "$fake_port" &
      pids+=($!)
      upstream="http://127.0.0.1:$fake_port"
      wait_for "$upstream/"
      export SHOOTOUT_MODEL_NAME="${SHOOTOUT_MODEL_NAME:-fake-gpt}"
    fi
    : "${SHOOTOUT_MODEL_NAME:?set SHOOTOUT_MODEL_NAME to the model id the provider expects}"
    find "$tapes" -name '*.json' -delete
    start_proxy record "$upstream"
    # A real model fails some tasks; that is what gets recorded, not an error here.
    run_suite "$results" || echo "tapes: some runs failed; recorded as they happened"
    tape lint "$tapes"
    echo "tapes: recorded $(find "$tapes" -name '*.json' | wc -l | tr -d ' ') exchanges in $tapes"
    ;;
  replay)
    if ! find "$tapes" -name '*.json' | grep -q .; then
      echo "tapes: no tapes in $tapes; record them with 'make tapes-record'" >&2
      exit 1
    fi
    # The model id is part of every recorded request, so replay asks for the same one.
    SHOOTOUT_MODEL_NAME="$(uv run --no-project python -c '
import json, pathlib, sys
tape = next(iter(sorted(pathlib.Path(sys.argv[1]).rglob("*.json"))))
print(json.loads(tape.read_text())["request"]["body"]["model"])' "$tapes")"
    export SHOOTOUT_MODEL_NAME
    start_proxy replay
    replayed="$(mktemp)"
    run_suite "$replayed" || true
    tape report --url "$url" --strict
    if ! diff -u "$results" "$replayed"; then
      echo "tapes: replay differs from the recording above (--- recorded, +++ replayed)" >&2
      exit 1
    fi
    echo "tapes: $(wc -l <"$results" | tr -d ' ') runs replayed exactly as recorded"
    ;;
  *)
    echo "usage: scripts/tapes.sh record|replay" >&2
    exit 2
    ;;
esac
