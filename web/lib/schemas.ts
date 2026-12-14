/**
 * Zod schemas for every payload the backend sends or receives.
 * They mirror `src/shootout/api/schemas.py` and the C1 model in
 * `src/shootout/adapters/export/c1.py`. `lib/api.ts` parses every response with them.
 */
import { z } from "zod";

const JsonValue = z.json();
const JsonObject = z.record(z.string(), JsonValue);
const NonNegativeInt = z.int().nonnegative();

export const HarnessListSchema = z.array(z.string().min(1));

export const CheckerSchema = z.enum(["exact", "numeric", "contains"]);

export const TaskSchema = z.object({
  id: z.string().min(1),
  prompt: z.string(),
  checker: CheckerSchema,
  expected_tools: z.array(z.string()),
});
export const TaskListSchema = z.array(TaskSchema);

export const StopReasonSchema = z.enum(["completed", "step_limit", "timeout", "error"]);

export const C1StepSchema = z.strictObject({
  index: NonNegativeInt,
  type: z.literal("tool_call"),
  name: z.string(),
  arguments: JsonObject,
  result: JsonValue,
  error: z.string().nullable(),
  duration_ms: NonNegativeInt,
});

export const UsageSchema = z.strictObject({
  input_tokens: NonNegativeInt,
  output_tokens: NonNegativeInt,
  cached_tokens: NonNegativeInt,
  cost_usd: z.number().nonnegative(),
});

/** Contract C1, schema version 1. */
export const TrajectorySchema = z.strictObject({
  schema_version: z.literal("1"),
  run_id: z.string(),
  task_id: z.string(),
  harness: z.string(),
  model: z.string(),
  steps: z.array(C1StepSchema),
  final_answer: z.string(),
  stop_reason: StopReasonSchema,
  usage: UsageSchema,
  duration_ms: NonNegativeInt,
});

export const RunStatusSchema = z.enum(["running", "finished"]);

export const RunViewSchema = z.object({
  id: z.string().min(1),
  harness: z.string(),
  task_id: z.string(),
  status: RunStatusSchema,
  // Pydantic emits ISO 8601; a naive timestamp (no offset) can come back from SQLite.
  created_at: z.iso.datetime({ offset: true, local: true }),
  passed: z.boolean().nullable(),
  trajectory: TrajectorySchema.nullable(),
  error: z.string().nullable(),
});

export const StandingSchema = z.object({
  harness: z.string(),
  runs: NonNegativeInt,
  passed: NonNegativeInt,
  pass_rate: z.number().min(0).max(1),
  p50_ms: NonNegativeInt,
  p95_ms: NonNegativeInt,
  mean_input_tokens: z.number().nonnegative(),
  mean_output_tokens: z.number().nonnegative(),
  mean_steps: z.number().nonnegative(),
});
export const LeaderboardSchema = z.array(StandingSchema);
/** `GET /leaderboard?by=task`: one row per harness on each task. */
export const TaskStandingSchema = StandingSchema.extend({ task_id: z.string() });
export const TaskLeaderboardSchema = z.array(TaskStandingSchema);

export const StartRunSchema = z.strictObject({
  harness: z.string().min(1).max(64),
  task_id: z.string().min(1).max(64),
  max_turns: z.int().min(1).max(50).optional(),
  timeout_s: z.number().gt(0).max(600).optional(),
  model: z.enum(["scripted", "openai-compatible"]).optional(),
});

/** FastAPI errors: a string from our handlers, a list of issues from request validation. */
export const ApiErrorBodySchema = z.object({
  detail: z.union([z.string(), z.array(z.looseObject({ msg: z.string() }))]),
});

// Server-Sent Events from GET /runs/{id}/events.

export const StartedEventSchema = z.object({
  harness: z.string(),
  task_id: z.string().optional(),
});

/** Live steps carry no `type` and may omit `duration_ms`; replayed steps carry both. */
export const StepEventSchema = z.object({
  index: NonNegativeInt,
  name: z.string(),
  arguments: JsonObject,
  result: JsonValue,
  error: z.string().nullable(),
  duration_ms: NonNegativeInt.optional(),
});

export const FinishedEventSchema = z.object({ passed: z.boolean() });

export type Task = z.infer<typeof TaskSchema>;
export type C1Step = z.infer<typeof C1StepSchema>;
export type Usage = z.infer<typeof UsageSchema>;
export type Trajectory = z.infer<typeof TrajectorySchema>;
export type StopReason = z.infer<typeof StopReasonSchema>;
export type RunView = z.infer<typeof RunViewSchema>;
export type Standing = z.infer<typeof StandingSchema>;
export type TaskStanding = z.infer<typeof TaskStandingSchema>;
export type StartRun = z.infer<typeof StartRunSchema>;
export type StartedEvent = z.infer<typeof StartedEventSchema>;
export type StepEvent = z.infer<typeof StepEventSchema>;
export type FinishedEvent = z.infer<typeof FinishedEventSchema>;

export type RunStreamEvent =
  | { type: "started"; data: StartedEvent }
  | { type: "step"; data: StepEvent }
  | { type: "finished"; data: FinishedEvent }
  | { type: "run"; data: RunView };

export const RUN_EVENT_TYPES = ["started", "step", "finished", "run"] as const;
export type RunEventType = (typeof RUN_EVENT_TYPES)[number];
