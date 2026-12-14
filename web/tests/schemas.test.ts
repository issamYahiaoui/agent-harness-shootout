import { describe, expect, it } from "vitest";

import {
  LeaderboardSchema,
  TaskLeaderboardSchema,
  RunViewSchema,
  StartRunSchema,
  StepEventSchema,
  TaskListSchema,
  TrajectorySchema,
} from "@/lib/schemas";
import { finishedRun } from "./fixtures";

describe("RunViewSchema", () => {
  it("accepts a finished run with a C1 trajectory", () => {
    const run = finishedRun();
    expect(RunViewSchema.parse(run)).toEqual(run);
  });

  it("accepts a running run without a trajectory", () => {
    const running = finishedRun({ status: "running", passed: null, trajectory: null });
    expect(RunViewSchema.parse(running).trajectory).toBeNull();
  });

  it("accepts a timestamp without an offset", () => {
    const run = finishedRun({ created_at: "2026-12-01T10:00:00.123456" });
    expect(RunViewSchema.safeParse(run).success).toBe(true);
  });

  it("rejects an unknown status", () => {
    expect(RunViewSchema.safeParse({ ...finishedRun(), status: "queued" }).success).toBe(false);
  });

  it("rejects a missing field", () => {
    const partial: Record<string, unknown> = { ...finishedRun() };
    delete partial.passed;
    expect(RunViewSchema.safeParse(partial).success).toBe(false);
  });

  it("rejects a malformed timestamp", () => {
    expect(RunViewSchema.safeParse({ ...finishedRun(), created_at: "yesterday" }).success).toBe(
      false,
    );
  });
});

describe("TrajectorySchema (C1)", () => {
  const trajectory = finishedRun().trajectory!;

  it("rejects another schema version", () => {
    expect(TrajectorySchema.safeParse({ ...trajectory, schema_version: "2" }).success).toBe(false);
  });

  it("rejects an unknown stop reason", () => {
    expect(TrajectorySchema.safeParse({ ...trajectory, stop_reason: "bored" }).success).toBe(false);
  });

  it("rejects extra keys, like the Python model", () => {
    expect(TrajectorySchema.safeParse({ ...trajectory, extra: 1 }).success).toBe(false);
  });

  it("rejects negative token counts", () => {
    const usage = { ...trajectory.usage, input_tokens: -1 };
    expect(TrajectorySchema.safeParse({ ...trajectory, usage }).success).toBe(false);
  });
});

describe("TaskListSchema", () => {
  it("accepts the task list", () => {
    const tasks = [{ id: "t1", prompt: "Add", checker: "numeric", expected_tools: ["calculator"] }];
    expect(TaskListSchema.parse(tasks)).toEqual(tasks);
  });

  it("rejects an unknown checker", () => {
    const tasks = [{ id: "t1", prompt: "Add", checker: "regex", expected_tools: [] }];
    expect(TaskListSchema.safeParse(tasks).success).toBe(false);
  });
});

describe("LeaderboardSchema", () => {
  const standing = {
    harness: "baseline",
    runs: 10,
    passed: 9,
    pass_rate: 0.9,
    p50_ms: 1200,
    p95_ms: 2100,
    mean_input_tokens: 800.5,
    mean_output_tokens: 60.2,
    mean_steps: 2.4,
  };

  it("accepts standings", () => {
    expect(LeaderboardSchema.parse([standing])).toEqual([standing]);
  });

  it("rejects a pass rate above 1", () => {
    expect(LeaderboardSchema.safeParse([{ ...standing, pass_rate: 1.5 }]).success).toBe(false);
  });

  it("rejects a fractional latency", () => {
    expect(LeaderboardSchema.safeParse([{ ...standing, p50_ms: 1.5 }]).success).toBe(false);
  });

  it("accepts per-task standings and needs their task id", () => {
    const row = { ...standing, task_id: "calc-arithmetic" };
    expect(TaskLeaderboardSchema.parse([row])).toEqual([row]);
    expect(TaskLeaderboardSchema.safeParse([standing]).success).toBe(false);
  });
});

describe("StepEventSchema", () => {
  it("accepts a live step without duration or type", () => {
    const step = { index: 0, name: "search", arguments: {}, result: null, error: null };
    expect(StepEventSchema.parse(step)).toEqual(step);
  });

  it("drops the type of a replayed step", () => {
    const step = { index: 0, type: "tool_call", name: "f", arguments: {}, result: 1, error: null };
    expect(StepEventSchema.parse(step)).not.toHaveProperty("type");
  });

  it("rejects arguments that are not an object", () => {
    const step = { index: 0, name: "f", arguments: [1], result: 1, error: null };
    expect(StepEventSchema.safeParse(step).success).toBe(false);
  });
});

describe("StartRunSchema", () => {
  it("enforces the API's limits", () => {
    expect(StartRunSchema.safeParse({ harness: "baseline", task_id: "t" }).success).toBe(true);
    expect(StartRunSchema.safeParse({ harness: "b", task_id: "t", max_turns: 51 }).success).toBe(
      false,
    );
    expect(StartRunSchema.safeParse({ harness: "b", task_id: "t", timeout_s: 0 }).success).toBe(
      false,
    );
    expect(StartRunSchema.safeParse({ harness: "", task_id: "t" }).success).toBe(false);
  });
});
