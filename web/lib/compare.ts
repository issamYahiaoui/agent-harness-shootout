/**
 * Side-by-side summary of two finished runs on the same task. Pure; no I/O.
 */
import type { RunView } from "./schemas";

export type Better = "a" | "b" | "tie" | "n/a";

export interface CompareRow {
  metric: string;
  a: number | boolean | null;
  b: number | boolean | null;
  /** b minus a, for numeric metrics. */
  delta: number | null;
  better: Better;
}

interface Metric {
  name: string;
  value: (run: RunView) => number | null;
}

const NUMERIC_METRICS: Metric[] = [
  { name: "steps", value: (run) => run.trajectory?.steps.length ?? null },
  { name: "input tokens", value: (run) => run.trajectory?.usage.input_tokens ?? null },
  { name: "output tokens", value: (run) => run.trajectory?.usage.output_tokens ?? null },
  { name: "duration ms", value: (run) => run.trajectory?.duration_ms ?? null },
];

/** Lower is better for every numeric metric; a pass beats a fail. */
export function compareRuns(a: RunView, b: RunView): CompareRow[] {
  const passRow: CompareRow = {
    metric: "passed",
    a: a.passed,
    b: b.passed,
    delta: null,
    better: betterPass(a.passed, b.passed),
  };
  return [passRow, ...NUMERIC_METRICS.map((metric) => numericRow(metric, a, b))];
}

function numericRow(metric: Metric, a: RunView, b: RunView): CompareRow {
  const va = metric.value(a);
  const vb = metric.value(b);
  if (va === null || vb === null) {
    return { metric: metric.name, a: va, b: vb, delta: null, better: "n/a" };
  }
  const better: Better = va === vb ? "tie" : va < vb ? "a" : "b";
  return { metric: metric.name, a: va, b: vb, delta: vb - va, better };
}

function betterPass(a: boolean | null, b: boolean | null): Better {
  if (a === null || b === null) return "n/a";
  if (a === b) return "tie";
  return a ? "a" : "b";
}
