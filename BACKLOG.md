# Backlog

Ranked; one item per working session, top first (STANDARDS 4.16). New ideas go at the bottom.
Each item lists why it matters and the check that says it is done.

- [x] **1. Real provider behind the `ChatModel` port (OpenAI-compatible chat completions).**
  Why: the shootout only runs on the scripted fake; a real model shows how harnesses differ when the model makes mistakes.
  Done when: `SHOOTOUT_MODEL=openai-compatible` with `SHOOTOUT_MODEL_BASE_URL` and `SHOOTOUT_MODEL_API_KEY` (contract C4) runs the suite through all five harnesses; an integration test replays a recorded response through a local HTTP fake; CI stays keyless; README documents it.
- [x] **2. Run the suite against a real model under a budget cap in the deployed demo.**
  Why: STANDARDS 4.12 allows real providers only behind a rate limit and a monthly cap.
  Done when: the API enforces a per-IP rate limit and a monthly token budget stored in Postgres, rejects runs past either with 429, and tests cover both limits.
- [x] **3. Postgres via Neon and Cloudflare Hyperdrive for the deployed API.**
  Why: the deployed container falls back to SQLite inside the container, so stored runs vanish when it sleeps.
  Done when: the deploy job binds a Hyperdrive configuration from secrets, the container reads its connection string, and the smoke test checks that a run survives a container restart.
  Delivered with Neon connected to directly from the container: Hyperdrive serves only Worker code and a container cannot reach it (ADR 0007). The smoke test restarts the container and checks the run is still stored.
- [ ] **4. Cross-replica live events with Postgres `LISTEN/NOTIFY`.**
  Why: live streams only work on the replica that started the run (ADR 0003).
  Done when: a `RunEvents` adapter over `LISTEN/NOTIFY` passes the existing events tests, plus a test with two app instances on one database where one streams a run the other started.
- [ ] **5. Measure parallel tool execution instead of hiding it.**
  Why: adapters serialise tool calls within a turn for stable trajectories, which hides the SDKs' parallelism.
  Done when: a `--parallel-tools` flag lets SDK adapters run calls concurrently, trajectories record start offsets, the benchmark reports both modes, and the contract tests still pass in both.
- [ ] **6. Streaming model port and time to first token.**
  Why: 4.7 asks for time to first token; the port is not streaming.
  Done when: `ChatModel.stream()` exists with a scripted streaming fake, at least the baseline and Pydantic AI adapters use it, and `gen_ai.client.inference.time_to_first_chunk` appears on the dashboard.
- [ ] **7. Harder tasks: recovery from tool errors and ambiguous instructions.**
  Why: all ten tasks are happy paths; harnesses differ most when a tool fails.
  Done when: three tasks are added whose scripts include a failing tool call and a retry, with checkers and fixtures, and every harness passes them.
- [ ] **8. Export trajectories to `agent-trajectory-evals` (contract C1) as an optional adapter.**
  Why: the series chain sends Shootout trajectories to Trail.
  Done when: `shootout export --format c1-jsonl` writes a file Trail's documented loader accepts, validated against `schemas/trajectory.v1.json` in a test, off by default.
- [ ] **9. Record and replay real-provider traffic with `llm-replay-proxy`.**
  Why: real-model runs (item 1) are slow and cost money in CI.
  Done when: pointing the provider base URL at the proxy (C4) is documented and an optional CI job replays a committed tape through all harnesses.
- [ ] **10. Per-task breakdown on the leaderboard page and API.**
  Why: the leaderboard averages across tasks, which hides where a harness loses time.
  Done when: `GET /leaderboard?by=task` and a toggle on the page show pass rate and p50 per harness per task, with API and UI tests.
- [ ] **11. Context-trimming comparison.**
  Why: the baseline trims context and the SDKs do not; long runs behave differently.
  Done when: a long-context task forces trimming, the trajectory records trimmed exchanges, and the README explains the difference with numbers from the benchmark.
