# Spec: agent-harness-shootout

Read `STANDARDS.md` first; it applies to everything here.

## `agent-harness-shootout` — 🤺 Shootout

**Pitch.** The same ten agent tasks run through five harnesses, with trajectories, tokens, latency and success side by side.

**Why it exists.** Published framework comparisons use single-tool toy agents and release no
code. No open repo runs these SDKs and a hand-written loop on multi-step tool tasks with
trajectory comparison.

**Stack.** Python, FastAPI, Postgres, Next.js.

**Scope.**
- Task suite: 10 tasks over fixture data, 1 to 6 tool calls each, with a checker per task (exact, numeric tolerance, contains).
- Tools (FastMCP definitions): calculator, search over fixture documents, fetch from a local fixture HTTP server, a stateful notebook.
- Port `AgentHarness.run(task, tools, limits) -> RunResult`; runs export as contract C1.
- Adapters: Claude Agent SDK, OpenAI Agents SDK, LangGraph, Pydantic AI, and `baseline`: a hand-written loop of about 200 lines (tool dispatch, step limit, context trimming). The baseline is the teaching piece; keep it readable.
- FastAPI: `POST /runs`, `GET /runs/{id}`, `GET /runs/{id}/events` (stream), `GET /leaderboard`.
- Next.js: start a run, watch the trajectory stream, compare two harnesses on one task, leaderboard.
- A scripted fake model per task so every adapter is testable without keys.
- Observability per 4.7, with a dashboard comparing harnesses.

**Out of scope.** Sub-agents, long-horizon tasks, code execution sandboxes, TypeScript SDK adapters.

**Acceptance.**
- All five adapters pass one shared contract test suite against the fake model.
- Step limit and timeout are enforced identically across adapters, with tests.
- Adding a sixth harness is one adapter file plus registration; the README shows how.
- The leaderboard regenerates from stored runs with one command.

**Milestones**
- [ ] M1 Domain, ports, task suite, fake model, baseline harness, CI
- [ ] M2 Adapters for Pydantic AI and LangGraph with the shared contract tests
- [ ] M3 Adapters for Claude Agent SDK and OpenAI Agents SDK; C1 export
- [ ] M4 FastAPI endpoints, Postgres persistence, streaming events, docker compose
- [ ] M5 Next.js UI: run, compare, leaderboard
- [ ] M6 Observability profile and dashboard, README, logo and banner, ADRs
