// Cloudflare Worker in front of the FastAPI service, which runs in a Cloudflare Container.
// The container is the same image as `docker compose` builds; nothing in the app depends on
// the Workers runtime. One named instance keeps live run events in one process (ADR 0003).
import { Container, getContainer } from "@cloudflare/containers";

interface Env {
  API: DurableObjectNamespace<ApiContainer>;
  /** Optional: a Postgres URL (e.g. Neon). Without it the demo stores runs in SQLite inside the container. */
  SHOOTOUT_DATABASE_URL?: string;
  /** JSON list of origins allowed to call the API, e.g. the web UI's URL. */
  SHOOTOUT_CORS_ORIGINS?: string;
  GIT_COMMIT?: string;
}

export class ApiContainer extends Container<Env> {
  defaultPort = 8000;
  sleepAfter = "10m";
  entrypoint = ["shootout", "serve", "--host", "0.0.0.0", "--migrate"];

  constructor(ctx: DurableObjectState<{}>, env: Env) {
    super(ctx, env);
    // The deployed demo always runs on the scripted fake model: it spends no LLM tokens.
    this.envVars = {
      SHOOTOUT_MODEL_DELAY_S: "0.4",
      SHOOTOUT_CORS_ORIGINS: env.SHOOTOUT_CORS_ORIGINS ?? '["*"]',
      SHOOTOUT_GIT_COMMIT: env.GIT_COMMIT ?? "unknown",
      ...(env.SHOOTOUT_DATABASE_URL ? { SHOOTOUT_DATABASE_URL: env.SHOOTOUT_DATABASE_URL } : {}),
    };
  }
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    return getContainer(env.API, "shootout-api").fetch(request);
  },
} satisfies ExportedHandler<Env>;
