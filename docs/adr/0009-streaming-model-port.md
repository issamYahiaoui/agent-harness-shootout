# 9. A streaming `ChatModel` port, and time to first chunk at the port

Status: accepted. Amends the consequences of ADR 0004.

## Context

Time to first token is one of the latency numbers people ask about first, and the GenAI
semantic conventions (v0.1.0, ADR 0004) define it as `gen_ai.client.inference.time_to_first_chunk`
for streamed calls. The `ChatModel` port only had `complete()`, which returns a whole turn, so
nothing in the project streamed and the metric could not be reported.

## Decision

- `ChatModel.stream(messages, tools)` sits beside `complete()`. It yields `TextDelta` and
  `ToolCallDelta` items as the model writes, then the whole `ModelResponse`, always last. Only
  that response carries usage and validated tool calls, so a consumer that does not care about
  deltas reads the stream to its end (`application/streaming.py: final_response`) and sees the
  same turn `complete()` would give.
- The scripted fake streams one delta per word and one per tool call after its fixed delay, so
  its time to first chunk is that delay. The OpenAI-compatible adapter sends `stream: true` with
  `stream_options.include_usage` and puts the chunks back together; tool arguments are
  validated once the stream ends, as before.
- `TracedChatModel` sets `gen_ai.request.stream` on every `chat` span. On streamed calls it
  records `gen_ai.response.time_to_first_chunk` and the
  `gen_ai.client.inference.time_to_first_chunk` histogram at the first delta that carries
  output. Chunks with only a role, an id or usage are not deltas, as the conventions require.
- The baseline loop and the Pydantic AI adapter stream. Pydantic AI gets a `FunctionModel` with
  a `stream_function`, and `Agent.run` is given an `event_stream_handler`, which is what makes it
  request a streamed response. Text passes through as it arrives; tool calls are handed over
  whole from the final response, where their arguments are complete and validated.
- LangGraph, the OpenAI Agents SDK and the Claude Agent SDK bridges still call `complete()`.

## Consequences

- The dashboard shows time to first chunk p50 and p95 per model, for the harnesses that stream.
- Streaming and non-streaming harnesses produce the same trajectories and token counts on the
  scripted fake; the contract suite checks both paths over HTTP.
- Time to first chunk is measured at the port, the same way for every provider adapter. It is
  not the SDKs' own streaming clients, which the bridges bypass (ADR 0002).
- Pattern: iterator over a turn; the final item doubles as the non-streaming result, so a
  second code path for usage and validation is not needed.
