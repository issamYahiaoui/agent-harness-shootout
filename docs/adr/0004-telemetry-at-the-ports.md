# 4. Telemetry at the ports, GenAI semantic conventions pinned to v0.1.0

Status: accepted (M6)

## Context

This project uses OpenTelemetry with the GenAI semantic conventions, pinned to release
v0.1.0 of `open-telemetry/semantic-conventions-genai` (still experimental), and prefers
what an SDK emits rather than hand-write spans. Here, every SDK reaches the model through the
`ChatModel` port and the tools through the `ToolBox` port (ADR 0002). The maintained
instrumentation libraries for the OpenAI Agents SDK, LangGraph and the Claude Agent SDK hook the
vendor clients (the `openai` client, LangChain chat models, the Claude Code CLI's own
telemetry), none of which run here; Pydantic AI's native instrumentation would trace its
`FunctionModel` bridge but not the other four harnesses.

## Decision

- Pin v0.1.0. The names used live in `adapters/telemetry/conventions.py`; a bump is one diff.
- Instrument the ports with decorators: `TracedHarness` (`invoke_agent {harness}`, the root
  span of a run), `TracedChatModel` (`chat {model}`, kind CLIENT) and `TracedToolBox`
  (`execute_tool {tool}`). Every harness gets the same spans and the same metrics, which is
  what a comparison needs. SDK-native instrumentation stays off so nothing is counted twice.
- Metrics: `gen_ai.invoke_agent.duration`, `gen_ai.invoke_agent.tool_calls`,
  `gen_ai.client.inference.duration`, `gen_ai.client.inference.time_to_first_chunk` (streamed
  calls only, ADR 0009), the `gen_ai.client.inference.usage.*` token counters,
  `gen_ai.execute_tool.duration` (with `error.type` on failures, which gives the tool error
  rate), plus two outside the conventions: `shootout.runs` (pass/fail per harness and commit)
  and `shootout.run.cost_usd`.
- Every scored run emits a `gen_ai.evaluation.result` event with `vcs.ref.head.revision`.
- Logs are JSON lines with `trace_id` and `span_id`.
- The model context is captured when a run creates its model, so `chat` spans join the run's
  trace even when the Claude Code CLI calls the model through the local endpoint from another
  task.
- Telemetry is on only when `SHOOTOUT_OTEL_ENDPOINT` resolves and accepts connections, which in
  compose means `--profile obs` is up. Prompts, completions, tool arguments and results are
  never recorded.

## Consequences

- Time to first token is reported as time to first chunk for streamed model calls, once the
  port could stream (ADR 0009).
- When a real provider adapter is added, its `gen_ai.provider.name` and cost must be set by
  that adapter; the scripted fake reports `shootout.scripted` and zero cost.
- This deviates from "use what the SDK emits" for Pydantic AI on purpose, for comparability;
  the README says so.
