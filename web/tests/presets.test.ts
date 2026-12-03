import { describe, expect, it } from "vitest";

import { ApiError } from "@/lib/api";
import { PRESETS, availablePresets, playgroundRun, startErrorMessage } from "@/lib/presets";
import { StartRunSchema } from "@/lib/schemas";

describe("playground presets", () => {
  it("offers two to four examples", () => {
    expect(PRESETS.length).toBeGreaterThanOrEqual(2);
    expect(PRESETS.length).toBeLessThanOrEqual(4);
  });

  it("hides presets the API does not offer", () => {
    const shown = availablePresets(["baseline"], ["calc-arithmetic", "search-calc-capacity"]);
    expect(shown.map((p) => p.label)).toEqual(["One tool call"]);
  });

  it("always pins runs to the scripted model", () => {
    const body = playgroundRun("langgraph", "search-calc-capacity");
    expect(body).toEqual({
      harness: "langgraph",
      task_id: "search-calc-capacity",
      model: "scripted",
    });
    expect(StartRunSchema.parse(body)).toEqual(body);
  });
});

describe("startErrorMessage", () => {
  it("explains a rate limit", () => {
    const error = new ApiError("rate limit: 20 runs per 3600 s", 429);
    expect(startErrorMessage(error)).toBe(
      "Too many runs from your address for now (rate limit: 20 runs per 3600 s). Try again later.",
    );
  });

  it("passes other errors through", () => {
    expect(startErrorMessage(new ApiError("unknown task: x", 422))).toBe(
      "Could not start the run: unknown task: x",
    );
  });
});
