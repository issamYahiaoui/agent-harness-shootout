/**
 * The typed client: the only module that talks to the Shootout API.
 * Every response, and every Server-Sent Event, is parsed with a Zod schema from `./schemas`.
 */
import { z } from "zod";

import {
  ApiErrorBodySchema,
  FinishedEventSchema,
  HarnessListSchema,
  LeaderboardSchema,
  TaskLeaderboardSchema,
  RUN_EVENT_TYPES,
  RunViewSchema,
  StartRunSchema,
  StartedEventSchema,
  StepEventSchema,
  TaskListSchema,
  type RunEventType,
  type RunStreamEvent,
  type RunView,
  type StartRun,
  type Standing,
  type TaskStanding,
  type Task,
} from "./schemas";

export const DEFAULT_API_URL = "http://localhost:8000";

const ApiUrlSchema = z.url({ protocol: /^https?$/ }).transform((url) => url.replace(/\/+$/, ""));

/**
 * The API base URL. `NEXT_PUBLIC_API_URL` is inlined at build time and used by the browser.
 * On the server, `INTERNAL_API_URL` (read at runtime) takes precedence, for setups where the
 * API has a different address inside the network (for example `http://api:8000` in compose).
 */
export function apiBaseUrl(): string {
  const internal = typeof window === "undefined" ? process.env.INTERNAL_API_URL : undefined;
  return resolveApiUrl(internal || process.env.NEXT_PUBLIC_API_URL);
}

export function resolveApiUrl(raw: string | undefined): string {
  const parsed = ApiUrlSchema.safeParse(raw || DEFAULT_API_URL);
  if (!parsed.success) {
    throw new ApiError(`invalid API URL ${JSON.stringify(raw)}: ${z.prettifyError(parsed.error)}`);
  }
  return parsed.data;
}

/** The public URL, as a browser sees it (used in messages and for EventSource). */
export function publicApiUrl(): string {
  return resolveApiUrl(process.env.NEXT_PUBLIC_API_URL);
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type Fetch = typeof fetch;

export interface ClientOptions {
  baseUrl?: string;
  fetch?: Fetch;
}

/** One API client. Pages use the default instance; tests pass their own `fetch`. */
export function createClient(options: ClientOptions = {}) {
  const doFetch: Fetch = options.fetch ?? ((input, init) => fetch(input, init));
  const base = () => options.baseUrl ?? apiBaseUrl();

  async function request<T>(path: string, schema: z.ZodType<T>, init?: RequestInit): Promise<T> {
    const url = `${base()}${path}`;
    let response: Response;
    try {
      response = await doFetch(url, { cache: "no-store", ...init });
    } catch (cause) {
      throw new ApiError(`cannot reach the API at ${base()}: ${describe(cause)}`);
    }
    const body: unknown = await response.json().catch(() => undefined);
    if (!response.ok) {
      throw new ApiError(errorDetail(body) ?? `HTTP ${response.status}`, response.status);
    }
    const parsed = schema.safeParse(body);
    if (!parsed.success) {
      throw new ApiError(`unexpected response from ${path}: ${z.prettifyError(parsed.error)}`);
    }
    return parsed.data;
  }

  return {
    listHarnesses: (): Promise<string[]> => request("/harnesses", HarnessListSchema),
    listTasks: (): Promise<Task[]> => request("/tasks", TaskListSchema),
    leaderboard: (): Promise<Standing[]> => request("/leaderboard", LeaderboardSchema),
    leaderboardByTask: (): Promise<TaskStanding[]> =>
      request("/leaderboard?by=task", TaskLeaderboardSchema),

    async startRun(body: StartRun): Promise<RunView> {
      const payload = StartRunSchema.safeParse(body);
      if (!payload.success) {
        throw new ApiError(`invalid run request: ${z.prettifyError(payload.error)}`);
      }
      return request("/runs", RunViewSchema, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(payload.data),
      });
    },

    /** The run, or `null` when the API does not know it. */
    async getRun(id: string): Promise<RunView | null> {
      try {
        return await request(`/runs/${encodeURIComponent(id)}`, RunViewSchema);
      } catch (error) {
        if (error instanceof ApiError && error.status === 404) return null;
        throw error;
      }
    },
  };
}

export type ApiClient = ReturnType<typeof createClient>;

export const api: ApiClient = createClient();

export function runEventsUrl(id: string, baseUrl: string = publicApiUrl()): string {
  return `${baseUrl}/runs/${encodeURIComponent(id)}/events`;
}

/** Parse one SSE message (its event name and raw `data`) into a typed event. */
export function parseRunEvent(type: RunEventType, rawData: string): RunStreamEvent {
  let data: unknown;
  try {
    data = JSON.parse(rawData);
  } catch {
    throw new ApiError(`event "${type}" carries data that is not JSON`);
  }
  const fail = (error: z.ZodError): never => {
    throw new ApiError(`unexpected "${type}" event: ${z.prettifyError(error)}`);
  };
  switch (type) {
    case "started": {
      const parsed = StartedEventSchema.safeParse(data);
      return parsed.success ? { type, data: parsed.data } : fail(parsed.error);
    }
    case "step": {
      const parsed = StepEventSchema.safeParse(data);
      return parsed.success ? { type, data: parsed.data } : fail(parsed.error);
    }
    case "finished": {
      const parsed = FinishedEventSchema.safeParse(data);
      return parsed.success ? { type, data: parsed.data } : fail(parsed.error);
    }
    case "run": {
      const parsed = RunViewSchema.safeParse(data);
      return parsed.success ? { type, data: parsed.data } : fail(parsed.error);
    }
  }
}

export interface RunSubscription {
  close(): void;
}

/**
 * Follow a run's event stream in the browser. Calls `onEvent` for each parsed event and
 * closes the stream after the final `run` event (the server ends the stream there; without
 * closing, EventSource would reconnect and replay).
 */
export function subscribeToRun(
  id: string,
  onEvent: (event: RunStreamEvent) => void,
  onError: (error: ApiError) => void,
): RunSubscription {
  const source = new EventSource(runEventsUrl(id));
  let done = false;
  const close = () => {
    done = true;
    source.close();
  };
  for (const type of RUN_EVENT_TYPES) {
    source.addEventListener(type, (message: MessageEvent<string>) => {
      if (done) return;
      let event: RunStreamEvent;
      try {
        event = parseRunEvent(type, message.data);
      } catch (error) {
        close();
        onError(error instanceof ApiError ? error : new ApiError(describe(error)));
        return;
      }
      if (event.type === "run") close();
      onEvent(event);
    });
  }
  source.addEventListener("error", () => {
    if (done) return;
    // EventSource retries on its own while CONNECTING; CLOSED means it gave up.
    if (source.readyState === EventSource.CLOSED) {
      close();
      onError(new ApiError(`lost the event stream from ${publicApiUrl()}`));
    }
  });
  return { close };
}

function errorDetail(body: unknown): string | undefined {
  const parsed = ApiErrorBodySchema.safeParse(body);
  if (!parsed.success) return undefined;
  const { detail } = parsed.data;
  return typeof detail === "string" ? detail : detail.map((issue) => issue.msg).join("; ");
}

function describe(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
