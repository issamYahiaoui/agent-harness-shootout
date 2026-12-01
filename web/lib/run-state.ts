/**
 * The state of one streamed run, built from SSE events by a pure reducer.
 */
import type { RunStreamEvent, RunView, StepEvent } from "./schemas";

export type RunPhase = "connecting" | "streaming" | "finished" | "failed";

export interface RunState {
  phase: RunPhase;
  harness: string | null;
  taskId: string | null;
  steps: StepEvent[];
  passed: boolean | null;
  run: RunView | null;
  error: string | null;
}

export const initialRunState: RunState = {
  phase: "connecting",
  harness: null,
  taskId: null,
  steps: [],
  passed: null,
  run: null,
  error: null,
};

export type RunAction = RunStreamEvent | { type: "error"; message: string };

export function runReducer(state: RunState, action: RunAction): RunState {
  switch (action.type) {
    case "started":
      return {
        ...state,
        phase: "streaming",
        harness: action.data.harness,
        taskId: action.data.task_id ?? state.taskId,
      };
    case "step":
      return { ...state, phase: "streaming", steps: upsertStep(state.steps, action.data) };
    case "finished":
      return { ...state, passed: action.data.passed };
    case "run":
      return fromRun(action.data, state);
    case "error":
      return state.phase === "finished"
        ? state
        : { ...state, phase: "failed", error: action.message };
  }
}

/** State for a run that is already stored (the permalink page, or the final `run` event). */
export function fromRun(run: RunView, previous: RunState = initialRunState): RunState {
  const steps = run.trajectory
    ? run.trajectory.steps.map(({ index, name, arguments: args, result, error, duration_ms }) => ({
        index,
        name,
        arguments: args,
        result,
        error,
        duration_ms,
      }))
    : previous.steps;
  return {
    phase: run.status === "finished" ? "finished" : previous.phase,
    harness: run.harness,
    taskId: run.task_id,
    steps,
    passed: run.passed,
    run,
    error: run.error,
  };
}

/** Steps can be replayed after a reconnect; keep one per index, in order. */
function upsertStep(steps: StepEvent[], step: StepEvent): StepEvent[] {
  const others = steps.filter((existing) => existing.index !== step.index);
  return [...others, step].sort((a, b) => a.index - b.index);
}
