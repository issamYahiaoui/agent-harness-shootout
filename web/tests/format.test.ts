import { describe, expect, it } from "vitest";

import { describeStopReason, formatMs, formatPercent, formatSigned } from "@/lib/format";

describe("format", () => {
  it("formats durations", () => {
    expect(formatMs(undefined)).toBe("–");
    expect(formatMs(12.4)).toBe("12 ms");
    expect(formatMs(1230)).toBe("1.23 s");
    expect(formatMs(12_345)).toBe("12.3 s");
  });

  it("formats ratios and deltas", () => {
    expect(formatPercent(0.9)).toBe("90%");
    expect(formatSigned(1200)).toBe("+1,200");
    expect(formatSigned(-3)).toBe("−3");
    expect(formatSigned(0)).toBe("0");
  });

  it("describes stop reasons", () => {
    expect(describeStopReason("step_limit")).toBe("step limit reached");
    expect(describeStopReason("other")).toBe("other");
  });
});
