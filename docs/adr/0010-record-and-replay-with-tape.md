# 10. Record and replay model traffic with Tape, through every harness

Status: accepted.

## Context

Runs against a real model (`SHOOTOUT_MODEL=openai-compatible`) show how the harnesses differ
when the model makes mistakes, but they are slow, cost money and need a key, so CI could only
use the scripted fake. The OpenAI-compatible adapter already takes a base URL (ADR 0002), so a
record-and-replay proxy in front of the provider needs no code in the adapter.

Replaying a recording only works if the same run sends the same requests again. Four of the
harnesses do. The Claude Agent SDK's CLI writes its own environment block into the system
prompt: a fresh temporary working directory, today's date, the OS version and its own version.
It also inherited the host's Claude Code variables, so a run started inside a Claude Code
session sent that session's context (including the signed-in user's email) to the model.

## Decision

- Tape (`llm-replay-proxy`) sits between the adapter and the provider. `scripts/tapes.sh record`
  runs every harness on every task through Tape in record mode; `replay` runs them again against
  the committed tapes in `tapes/` with no network and no key. Tape scrubs keys from tapes.
- The rules in `tapes/redact.txt` replace the changing parts of the CLI's prompt with
  `[redacted]`, on the tape and on each replayed request alike, so the match is exact on
  everything else. A contract test runs each harness twice and compares the request bodies with
  the same rules, so a new changing field fails in the unit suite, not only in the replay job.
- The Claude harness clears every inherited `CLAUDE*`, `CCR_*` and `ANTHROPIC_*` variable
  before it sets its own, so the host's setup never reaches the prompt or a tape.
- Recording writes one summary line per run (`tapes/results.txt`: pass or fail, stop reason,
  steps, overlap, tokens). Replay fails if any request has no tape (`tape report --strict`) or
  if any line differs. Only the wall time is left out: replay is instant.
- The `Tapes` workflow replays the committed tapes on every push and pull request, and fails
  if none are committed; a unit test checks they cover every harness on every task. Run by hand
  with `record`, it records new tapes from the scripted model, or from a provider given its
  base URL, a model id and the `SHOOTOUT_MODEL_API_KEY` secret, replays them, and uploads them
  as an artifact to review and commit.

## Consequences

- Tapes are recorded on the CI runner: the redacted prompt still says `Platform: linux`, so a
  recording made on macOS replays only on macOS.
- An SDK upgrade that changes what a harness sends makes the replay miss with a diff against
  the nearest tape. That is intended: the tapes are re-recorded in the same pull request.
- Recording from a provider spends tokens for 5 harnesses times 14 tasks; a small model keeps
  that to a few cents. Recorded failures replay as failures.
- Requests are matched in order when the same request was recorded more than once, so replay
  runs the harnesses in the order they were recorded (the CLI's order).
