# 2. SDK adapters drive the shared `ChatModel` port

Status: accepted (M2)

## Context

Every harness must run against the scripted fake model in CI with no keys, and a comparison
between harnesses should measure the agent loop, not differences between provider clients.
Each SDK has its own model abstraction: Pydantic AI has `Model` (and `FunctionModel`),
LangGraph nodes call whatever they like, the OpenAI Agents SDK has `Model`, and the Claude
Agent SDK talks to the Anthropic Messages API through the Claude Code CLI.

## Decision

Each SDK adapter hands its SDK a thin model bridge that converts the SDK's message history
into provider-neutral `Message`s, calls the `ChatModel` port, and converts the response back:

- Pydantic AI: `FunctionModel` with a function that calls the port (since ADR 0009, a stream
  function that reads `ChatModel.stream`).
- LangGraph: the agent node calls the port directly.
- OpenAI Agents SDK: a `Model` implementation that calls the port.
- Claude Agent SDK: the CLI is pointed (contract C4, `ANTHROPIC_BASE_URL`) at a local
  Messages API endpoint that serves the port.

The bridge also calls `RunRecorder.begin_turn()` before every request (ADR 0001).

## Consequences

- One fake, one set of scripts, one contract suite for all five harnesses.
- A real provider is one `ChatModel` adapter and works under every harness at once.
- The numbers show loop overhead (message conversion, graph scheduling, validation), not the
  overhead of each vendor's HTTP client. That is the comparison the repo is about; the README
  says so.
- Patterns: adapter (each bridge), strategy (the `ModelSource` chosen at the composition root).
