import type { RunView } from "@/lib/schemas";

/** A finished run as GET /runs/{id} returns it. */
export function finishedRun(overrides: Partial<RunView> = {}): RunView {
  return {
    id: "3f1c9a52-0000-4000-8000-000000000001",
    harness: "baseline",
    task_id: "search-calc-capacity",
    status: "finished",
    created_at: "2026-12-01T10:00:00.123456Z",
    passed: true,
    error: null,
    trajectory: {
      schema_version: "1",
      run_id: "3f1c9a52-0000-4000-8000-000000000001",
      task_id: "search-calc-capacity",
      harness: "baseline",
      model: "scripted-fake",
      steps: [
        {
          index: 0,
          type: "tool_call",
          name: "search",
          arguments: { query: "capacity" },
          result: [{ id: "doc-1", text: "capacity 120" }],
          error: null,
          duration_ms: 4,
        },
        {
          index: 1,
          type: "tool_call",
          name: "calculator",
          arguments: { expression: "120 * 3" },
          result: 360,
          error: null,
          duration_ms: 1,
        },
      ],
      final_answer: "360",
      stop_reason: "completed",
      usage: { input_tokens: 812, output_tokens: 64, cached_tokens: 0, cost_usd: 0 },
      duration_ms: 1230,
    },
    ...overrides,
  };
}
