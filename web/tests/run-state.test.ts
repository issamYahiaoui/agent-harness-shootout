import { describe, expect, it } from "vitest";

import { fromRun, initialRunState, runReducer, type RunAction } from "@/lib/run-state";
import { finishedRun } from "./fixtures";

const step = (index: number, name = "search") => ({
  index,
  name,
  arguments: {},
  result: null,
  error: null,
});

function replay(actions: RunAction[]) {
  return actions.reduce(runReducer, initialRunState);
}

describe("runReducer", () => {
  it("follows a run from start to finish", () => {
    const run = finishedRun();
    const state = replay([
      { type: "started", data: { harness: "baseline", task_id: "search-calc-capacity" } },
      { type: "step", data: step(0) },
      { type: "step", data: step(1, "calculator") },
      { type: "finished", data: { passed: true } },
      { type: "run", data: run },
    ]);
    expect(state.phase).toBe("finished");
    expect(state.passed).toBe(true);
    expect(state.run).toEqual(run);
    // The stored trajectory replaces live steps and brings durations.
    expect(state.steps.map((s) => s.duration_ms)).toEqual([4, 1]);
  });

  it("is streaming after the first step", () => {
    const state = replay([
      { type: "started", data: { harness: "baseline" } },
      { type: "step", data: step(0) },
    ]);
    expect(state.phase).toBe("streaming");
    expect(state.steps).toHaveLength(1);
  });

  it("keeps one step per index when events are replayed", () => {
    const state = replay([
      { type: "step", data: step(1) },
      { type: "step", data: step(0) },
      { type: "step", data: step(1, "calculator") },
    ]);
    expect(state.steps.map((s) => [s.index, s.name])).toEqual([
      [0, "search"],
      [1, "calculator"],
    ]);
  });

  it("records a stream error", () => {
    const state = replay([{ type: "error", message: "lost the event stream" }]);
    expect(state).toMatchObject({ phase: "failed", error: "lost the event stream" });
  });

  it("ignores an error after the run finished", () => {
    const state = replay([
      { type: "run", data: finishedRun() },
      { type: "error", message: "late" },
    ]);
    expect(state.phase).toBe("finished");
  });
});

describe("fromRun", () => {
  it("builds the state of a stored run", () => {
    const state = fromRun(finishedRun({ passed: false }));
    expect(state).toMatchObject({ phase: "finished", passed: false, harness: "baseline" });
    expect(state.steps).toHaveLength(2);
  });
});
