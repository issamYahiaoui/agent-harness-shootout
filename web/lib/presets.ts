import { ApiError } from "@/lib/api";
import type { StartRun } from "@/lib/schemas";

/** The playground always runs on the scripted model, so a visit never spends LLM tokens. */
export const PLAYGROUND_MODEL = "scripted";

export interface Preset {
  label: string;
  harness: string;
  taskId: string;
}

/** Shown as one-click examples. The first runs as soon as the page opens. */
export const PRESETS: readonly Preset[] = [
  { label: "One tool call", harness: "baseline", taskId: "calc-arithmetic" },
  { label: "Search, then calculate", harness: "langgraph", taskId: "search-calc-capacity" },
  { label: "Six-step audit", harness: "pydantic-ai", taskId: "open-orders-audit" },
  { label: "Recover from a tool error", harness: "openai-agents", taskId: "recover-order-id" },
];

/** Presets whose harness and task the API offers, so a renamed task never shows a dead button. */
export function availablePresets(
  harnesses: readonly string[],
  taskIds: readonly string[],
): Preset[] {
  return PRESETS.filter((p) => harnesses.includes(p.harness) && taskIds.includes(p.taskId));
}

export function playgroundRun(harness: string, taskId: string): StartRun {
  return { harness, task_id: taskId, model: PLAYGROUND_MODEL };
}

/** What the visitor reads when a run cannot start. */
export function startErrorMessage(error: unknown): string {
  const message = error instanceof Error ? error.message : String(error);
  if (error instanceof ApiError && error.status === 429) {
    return `Too many runs from your address for now (${message}). Try again later.`;
  }
  return `Could not start the run: ${message}`;
}
