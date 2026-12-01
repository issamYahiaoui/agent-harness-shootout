# 🤺 Shootout

The same ten agent tasks run through five harnesses, with trajectories, tokens, latency and success side by side.

> [!NOTE]
> Under construction. Milestone M1 is in: the domain, ports, task suite, scripted fake model
> and the hand-written baseline harness. The SDK adapters, API, UI and dashboards follow; see
> `ROADMAP.md`.

## Quickstart

Requires Python 3.12+ and [uv](https://github.com/astral-sh/uv). No API keys.

```sh
uv sync
uv run shootout run                 # all tasks through every registered harness
uv run shootout run --out runs/     # also write each run as a C1 trajectory JSON file
```

`make lint typecheck test` runs the checks CI runs. `docker build -t shootout . && docker run --rm shootout`
runs the suite in a container.

## How it works

```mermaid
flowchart LR
  CLI[cli] --> UC[RunTasks use case]
  UC --> H{{AgentHarness port}}
  H --> B[baseline loop]
  B --> M{{ChatModel port}}
  M --> F[scripted fake model]
  B --> T{{ToolBox port}}
  T --> R[RecordingToolBox] --> MCP[FastMCP tool server]
  MCP --> HTTP[fixture HTTP server]
  UC --> C[checker per task]
```

- **Tasks.** Ten tasks over a fictional logistics company (`src/shootout/suite/`). Each
  needs 1 to 6 tool calls and is judged by an exact, numeric-tolerance or contains checker.
- **Tools.** `calculator`, `search` over fixture documents, `fetch` from a local fixture
  HTTP server, and a stateful notebook (`notebook_write`, `notebook_read`). They are FastMCP
  tools, called over MCP in-process; each run gets a fresh server, so notebook state never
  leaks between runs.
- **Fake model.** A script per task plays the model's side of the conversation. The tools
  still run for real, so every harness is tested end to end without keys.
- **Baseline.** `src/shootout/adapters/harnesses/baseline.py` is a plain loop: ask the model,
  run the tools it asks for, repeat until it answers. It trims old tool exchanges whole when
  the context grows past a budget. It is the reference the SDK adapters are measured against.
- **Limits.** A step limit counts model requests; a timeout bounds the whole run. Both are
  enforced by shared code every adapter goes through (`application/recorder.py`, ADR 0001),
  and checked by one contract suite parameterised over all registered harnesses.
- **Output.** Each run is a C1 trajectory: steps with arguments, results, errors and
  durations, the final answer, the stop reason, token usage and wall time.

## Adding a harness

1. Write one adapter file in `src/shootout/adapters/harnesses/` that implements
   `AgentHarness.run(task, tools, limits) -> RunResult`. Build a `RunRecorder`, give the SDK
   tools that call through `RecordingToolBox`, call `recorder.begin_turn()` before each model
   request, and return `await run_within_limits(recorder, body)`.
2. Register it in `src/shootout/adapters/harnesses/registry.py`:

   ```python
   HARNESSES = {
       "baseline": BaselineHarness,
       "my-harness": MyHarness,
   }
   ```

The contract suite in `tests/contract/` then runs against it automatically.


<!-- SERIES:START -->
## Part of a series

Small, measured pieces of the agent stack. Each works alone and plugs into the next.

| | Repo | What it is |
|---|---|---|
| 📼 Tape | [`llm-replay-proxy`](https://github.com/issamYahiaoui/llm-replay-proxy) | Record real LLM API traffic once, replay it byte for byte in tests, in any language. |
| 🧰 Once | [`tool-once`](https://github.com/issamYahiaoui/tool-once) | Define an agent tool once in TypeScript; use it in every SDK and over MCP. |
| **🤺 Shootout** | [`agent-harness-shootout`](https://github.com/issamYahiaoui/agent-harness-shootout) | The same ten agent tasks run through five harnesses, with trajectories, tokens, latency and success side by side. |
| 👣 Trail | [`agent-trajectory-evals`](https://github.com/issamYahiaoui/agent-trajectory-evals) | pytest assertions for what an agent did, not just what it said, with the score change posted on every pull request. |
| 📒 Ledger | [`agent-memory-ledger`](https://github.com/issamYahiaoui/agent-memory-ledger) | A memory service for agents where every write records why it happened and every recall shows its score. |
| 🎧 Callsift | [`callsift`](https://github.com/issamYahiaoui/callsift) | Classify call recordings into a strict QA schema using several engines fused by deterministic rules, with reproducible evals. |
| 🚧 Gatekeeper | [`rag-pr-gate`](https://github.com/issamYahiaoui/rag-pr-gate) | A RAG service where no retrieval change merges without its effect on recall and citation correctness showing up on the pull request. |
| ✍️ Countersign | [`agent-tool-confirm`](https://github.com/issamYahiaoui/agent-tool-confirm) | Human approval for destructive agent tool calls, as a small library: the model cannot change the arguments between preview and execution. |
| ⏱️ Stopwatch | [`voice-latency-bench`](https://github.com/issamYahiaoui/voice-latency-bench) | How much latency does your voice agent framework add, and how do Arabic and English compare? |
| 📞 Caller | [`voice-agent-evals`](https://github.com/issamYahiaoui/voice-agent-evals) | Regression tests for voice agents with pre-recorded callers, so the same call is placed the same way every time. |
| 🔦 Beacon | [`agent-observability-grafana`](https://github.com/issamYahiaoui/agent-observability-grafana) | One Grafana stack for agents built on any SDK: collector rules that normalise each SDK's telemetry to the OpenTelemetry GenAI conventions, and dashboards built only on those names. |
| ✂️ Tailor | [`llm-context-fit`](https://github.com/issamYahiaoui/llm-context-fit) | Fit a conversation into a token budget without breaking it: tool results are cut by whole records, stay valid JSON, and say how much was removed. |
| 🧹 Thrift | [`prompt-cache-lint`](https://github.com/issamYahiaoui/prompt-cache-lint) | Find what breaks your prompt cache, offline, in CI, and put a price on it. |
| ⚖️ Verdict | [`llm-decide`](https://github.com/issamYahiaoui/llm-decide) | Ask a model a typed question and get probabilities, not prose. |
| 🚪 Open Door | [`ai-crawl-readiness`](https://github.com/issamYahiaoui/ai-crawl-readiness) | Can AI crawlers and answer engines actually read your site? One binary, one score, with evidence. |
| 🧱 Stack | [`agent-stack`](https://github.com/issamYahiaoui/agent-stack) | The whole series running together from one compose file. |
<!-- SERIES:END -->
