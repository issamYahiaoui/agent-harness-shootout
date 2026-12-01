/** Display helpers. Pure; no I/O. */

export function formatMs(ms: number | undefined | null): string {
  if (ms === undefined || ms === null) return "–";
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(ms < 10_000 ? 2 : 1)} s`;
}

export function formatCount(value: number, fractionDigits = 0): string {
  return value.toLocaleString("en-US", {
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: fractionDigits,
  });
}

export function formatPercent(ratio: number): string {
  return `${(ratio * 100).toFixed(0)}%`;
}

export function formatJson(value: unknown): string {
  if (typeof value === "string") return value;
  return JSON.stringify(value);
}

export function formatSigned(delta: number, unit = ""): string {
  if (delta === 0) return `0${unit}`;
  const sign = delta > 0 ? "+" : "−";
  return `${sign}${formatCount(Math.abs(delta))}${unit}`;
}

const STOP_REASONS: Record<string, string> = {
  completed: "completed",
  step_limit: "step limit reached",
  timeout: "timed out",
  error: "error",
};

export function describeStopReason(reason: string): string {
  return STOP_REASONS[reason] ?? reason;
}
