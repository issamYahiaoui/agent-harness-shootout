// Cloudflare Worker in front of the FastAPI service, which runs in a Cloudflare Container.
// The container is the same image as `docker compose` builds; nothing in the app depends on
// the Workers runtime. One named instance keeps live run events in one process (ADR 0003).
// Storage: Postgres on Neon, connected to directly from the container (ADR 0007).
import { Container, getContainer } from "@cloudflare/containers";

interface Env {
  API: DurableObjectNamespace<ApiContainer>;
  /** Optional: a Postgres URL, e.g. Neon's `postgresql://...?sslmode=require`. Without it the
   * demo stores runs in SQLite inside the container, which resets when the container stops. */
  SHOOTOUT_DATABASE_URL?: string;
  /** Set by each deploy to a fresh random value: lets the smoke test restart the container. */
  SHOOTOUT_OPS_TOKEN?: string;
  /** JSON list of origins allowed to call the API, e.g. the web UI's URL. */
  SHOOTOUT_CORS_ORIGINS?: string;
  GIT_COMMIT?: string;
  /** Optional, all three together: a real OpenAI-compatible model (contract C4). Without them
   * the demo runs on the scripted fake and spends no tokens. */
  SHOOTOUT_MODEL_BASE_URL?: string;
  SHOOTOUT_MODEL_NAME?: string;
  SHOOTOUT_MODEL_API_KEY?: string;
  /** Quotas (STANDARDS 4.12): runs per client address per hour, model tokens per month. */
  SHOOTOUT_RATE_LIMIT_RUNS?: string;
  SHOOTOUT_MONTHLY_TOKEN_BUDGET?: string;
}

/** Real-model settings, or none when any of the three secrets is missing. */
function realModel(env: Env): Record<string, string> {
  const { SHOOTOUT_MODEL_BASE_URL: baseUrl, SHOOTOUT_MODEL_NAME: name } = env;
  const key = env.SHOOTOUT_MODEL_API_KEY;
  if (!baseUrl || !name || !key) return {};
  return {
    SHOOTOUT_MODEL: "openai-compatible",
    SHOOTOUT_MODEL_BASE_URL: baseUrl,
    SHOOTOUT_MODEL_NAME: name,
    SHOOTOUT_MODEL_API_KEY: key,
  };
}

export class ApiContainer extends Container<Env> {
  defaultPort = 8000;
  sleepAfter = "10m";
  entrypoint = ["shootout", "serve", "--host", "0.0.0.0", "--migrate"];

  constructor(ctx: DurableObjectState<{}>, env: Env) {
    super(ctx, env);
    // The scripted fake by default; a real model only behind the per-client rate limit and the
    // monthly token budget, which are always on here and stored in the API's database.
    this.envVars = {
      SHOOTOUT_MODEL_DELAY_S: "0.4",
      ...realModel(env),
      // Cloudflare's edge sets this header on every request and overwrites any client value.
      SHOOTOUT_CLIENT_IP_HEADER: "cf-connecting-ip",
      SHOOTOUT_RATE_LIMIT_RUNS: env.SHOOTOUT_RATE_LIMIT_RUNS ?? "20",
      SHOOTOUT_RATE_LIMIT_WINDOW_S: "3600",
      SHOOTOUT_MONTHLY_TOKEN_BUDGET: env.SHOOTOUT_MONTHLY_TOKEN_BUDGET ?? "2000000",
      SHOOTOUT_CORS_ORIGINS: env.SHOOTOUT_CORS_ORIGINS ?? '["*"]',
      SHOOTOUT_GIT_COMMIT: env.GIT_COMMIT ?? "unknown",
      ...(env.SHOOTOUT_DATABASE_URL ? { SHOOTOUT_DATABASE_URL: env.SHOOTOUT_DATABASE_URL } : {}),
    };
  }
}

const RESTART_PATH = "/_ops/restart";

/** Constant-time check of `Authorization: Bearer <SHOOTOUT_OPS_TOKEN>`. No token, no access. */
function isOperator(request: Request, env: Env): boolean {
  const token = env.SHOOTOUT_OPS_TOKEN;
  if (!token) return false;
  const encoder = new TextEncoder();
  const expected = encoder.encode(`Bearer ${token}`);
  const given = encoder.encode(request.headers.get("authorization") ?? "");
  return given.byteLength === expected.byteLength && crypto.subtle.timingSafeEqual(given, expected);
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const container = getContainer(env.API, "shootout-api");
    if (new URL(request.url).pathname === RESTART_PATH) {
      if (request.method !== "POST" || !isOperator(request, env)) {
        return new Response("not found", { status: 404 });
      }
      // The next request starts a fresh container with a fresh disk: only the database remains.
      await container.stop();
      return new Response(null, { status: 204 });
    }
    return container.fetch(request);
  },
} satisfies ExportedHandler<Env>;
