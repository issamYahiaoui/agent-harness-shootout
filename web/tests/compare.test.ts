import { describe, expect, it } from "vitest";

import { compareRuns } from "@/lib/compare";
import { finishedRun } from "./fixtures";

describe("compareRuns", () => {
  const a = finishedRun();
  const slower = finishedRun({
    harness: "langgraph",
    passed: false,
    trajectory: {
      ...a.trajectory!,
      harness: "langgraph",
      steps: [...a.trajectory!.steps, { ...a.trajectory!.steps[1]!, index: 2 }],
      usage: { ...a.trajectory!.usage, input_tokens: 1000, output_tokens: 64 },
      duration_ms: 2000,
    },
  });

  it("reports each metric with b minus a and the better side", () => {
    const rows = compareRuns(a, slower);
    expect(rows).toEqual([
      { metric: "passed", a: true, b: false, delta: null, better: "a" },
      { metric: "steps", a: 2, b: 3, delta: 1, better: "a" },
      { metric: "input tokens", a: 812, b: 1000, delta: 188, better: "a" },
      { metric: "output tokens", a: 64, b: 64, delta: 0, better: "tie" },
      { metric: "duration ms", a: 1230, b: 2000, delta: 770, better: "a" },
    ]);
  });

  it("is symmetric", () => {
    const rows = compareRuns(slower, a);
    expect(rows.map((r) => r.better)).toEqual(["b", "b", "b", "tie", "b"]);
  });

  it("marks metrics of a run without a trajectory as not comparable", () => {
    const broken = finishedRun({ passed: null, trajectory: null, error: "crashed" });
    const rows = compareRuns(a, broken);
    expect(rows.every((r) => r.better === "n/a")).toBe(true);
    expect(rows[1]).toMatchObject({ a: 2, b: null, delta: null });
  });
});
