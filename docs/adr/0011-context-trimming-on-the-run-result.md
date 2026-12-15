# 11. Context trimming is measured with a long-context task and kept on the run result

Status: accepted.

## Context

The baseline loop trims its context: once a request would pass a character budget
(32,000 characters, about 8,000 tokens), it leaves the oldest tool exchanges out. The four SDK
adapters send the whole conversation on every turn. None of the first thirteen tasks came near
the budget, so the difference never showed in a trajectory, a token count or the benchmark,
and a reader could not tell from the output that the loops behave differently on long runs.

## Decision

- A long-context task, `long-manifest-audit`, reads three warehouse manifests of about 14,000
  characters each, one per turn, then adds up a figure from each with the calculator. Two
  manifests fit the budget; the third does not, so the baseline's last two requests leave the
  first manifest out.
- `trim_context` returns what it sent and what it left out (`TrimmedContext`). The baseline
  hands that to `RunRecorder.record_trim`, and the run result carries one `ContextTrim` per
  request that left something out: the turn, the exchanges and characters left out, and the
  characters sent.
- `ContextTrim` is not part of the C1 document. C1 steps are tool calls and the schema is
  shared with other trajectory tools; trims stay on the in-memory run result, like the step
  start offsets (`started_ms`). The terminal report shows a `trimmed` column, and the benchmark
  records trims in its raw results and renders a table of exchanges left out and input tokens
  per harness on the tasks where any harness trimmed.
- SDK adapters record no trims. If an SDK gains its own trimming or compaction, its adapter
  should report it through the same recorder call.

## Consequences

- The benchmark shows the effect in numbers: on the long-context task the baseline sends fewer
  input tokens than the SDK harnesses, which send every manifest on every turn.
- On the scripted model every harness still passes, because the script does not depend on what
  the model sees. A real model on the baseline answers without the first manifest in view;
  the trim note tells it that something was left out, and it can fetch again. Trimming trades
  tokens for that risk, and this task makes the trade visible.
- Stored runs and `--out` files do not carry trims. A consumer that needs them runs the suite
  in process or reads the benchmark's raw results.
