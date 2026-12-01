# 1. One recorder and one limit guard shared by every harness

Status: accepted (M1)

## Context

The shootout compares harnesses. A comparison is only fair if a "step" and a "timeout"
mean the same thing in every adapter, and if trajectories are recorded the same way.
Each SDK has its own notion of a limit (request limits, recursion limits, max turns) and
its own way of reporting tool calls.

## Decision

- A step limit counts **model requests** (`Limits.max_turns`). Turn-based limits are the
  common denominator across the SDKs on the roadmap. The run stops with `step_limit` when
  the harness asks for one request more than allowed.
- `RunRecorder.begin_turn()` is called before every model request. SDK adapters call it
  from the model wrapper they hand to the SDK, so the SDK's own limit is not what stops
  the run.
- Tool calls are recorded by `RecordingToolBox`, a decorator over the `ToolBox` port.
  Adapters give the SDK tools that call through it, so steps, durations and errors are
  captured identically.
- `run_within_limits` wraps the harness body in `asyncio.timeout` and maps how it ended
  to a C1 stop reason: completed, step_limit, timeout or error. Partial trajectories are
  kept on every ending.

The shared contract suite (`tests/contract/`) is parameterised over the harness registry,
so each new adapter is held to these rules without new tests.

## Consequences

- Patterns used: adapter (each SDK behind `AgentHarness`), decorator (`RecordingToolBox`),
  registry (`adapters/harnesses/registry.py`).
- An SDK that cannot route its model calls through our wrapper cannot be limited
  identically; such an adapter must say so in its docstring and in the README.
- Tools run sequentially within a turn in the baseline. SDKs that run tool calls in
  parallel may record steps of one turn in a different order; the contract tests compare
  tool names per task, which the fake model's scripts keep unambiguous.
