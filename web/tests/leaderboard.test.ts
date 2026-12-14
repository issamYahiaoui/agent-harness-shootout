import { describe, expect, it } from "vitest";

import { LEADERBOARD_VIEWS, leaderboardView } from "@/lib/leaderboard";

describe("leaderboardView", () => {
  it("reads the by-task view from the search parameter", () => {
    expect(leaderboardView("task")).toBe("task");
    expect(leaderboardView(["task", "harness"])).toBe("task");
  });

  it("falls back to the per-harness view", () => {
    expect(leaderboardView(undefined)).toBe("harness");
    expect(leaderboardView("harness")).toBe("harness");
    expect(leaderboardView("model")).toBe("harness");
  });

  it("offers both views, per harness first", () => {
    expect(LEADERBOARD_VIEWS.map((view) => view.by)).toEqual(["harness", "task"]);
  });
});
