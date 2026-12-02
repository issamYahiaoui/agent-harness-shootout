# 7. Deployed storage: Neon, connected to directly from the container

Status: accepted

## Context

The deployed API runs in a Cloudflare Container behind a Worker (ADR 0005). A container's disk
is ephemeral: when it sleeps or is replaced, a SQLite file inside it is gone, and so are the
stored runs and the quota ledger (ADR 0006). STANDARDS 4.12 names Neon through Hyperdrive for
Postgres, and the backlog item asked the deploy job to bind a Hyperdrive configuration.

Hyperdrive is a binding for Worker code: `env.HYPERDRIVE.connectionString` points at a host the
Workers runtime intercepts in its own `connect()` calls. The API is a Python process inside the
container. The container's outbound interception in `@cloudflare/containers` (0.3.7) routes
HTTP and HTTPS requests to Worker handlers; it does not carry the Postgres wire protocol, so the
container cannot use the Hyperdrive host. Bridging it would mean a TCP-over-HTTP tunnel in the
Worker and a matching shim in the image, which is more code than the rest of the deploy.

## Decision

- The container connects to Neon directly over TLS. The connection string comes from the
  optional `SHOOTOUT_DATABASE_URL` deploy secret, which the deploy job ships with the Worker
  version (`wrangler deploy --secrets-file`) and the Worker passes to the container.
- `Settings.database_url` accepts the URL as Neon prints it: `postgres://` and `postgresql://`
  are rewritten to `postgresql+psycopg://`; query parameters such as `sslmode=require` pass
  through to libpq.
- The Worker exposes `POST /_ops/restart`, which stops the container. It answers 404 unless the
  request carries `Authorization: Bearer <SHOOTOUT_OPS_TOKEN>`, compared in constant time; the
  deploy job sets that secret to a fresh random value on every deploy and hands it only to the
  smoke test.
- `GET /health` returns an `instance` id that differs per process. With the database secret
  set, the smoke test starts a run, restarts the container, waits for a new `instance`, and
  fails unless the run is still there.

## Consequences

- No connection pooling at the edge: each container keeps its own SQLAlchemy pool (with
  `pool_pre_ping`) to Neon. With one container instance (ADR 0003) that is a handful of
  connections, well inside Neon's free tier.
- The first query after Neon scales to zero waits for it to wake (about a second).
- If Cloudflare adds TCP egress interception for containers, Hyperdrive can replace the direct
  URL without touching the app: only the Worker and the deploy job change.
