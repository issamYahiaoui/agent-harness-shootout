# 6. Rate limit and token budget kept in the database

Status: accepted

## Context

STANDARDS 4.12 allows a deployed demo to use a real provider only behind a rate limit and a
hard monthly budget. The API runs as one Cloudflare Container that sleeps when idle, and may
later run as several replicas, so limits held in process memory would reset or diverge.

## Decision

- A `UsageLedger` port with a SQL adapter over two tables: `run_admissions` (one row per
  admitted run, per hashed client address, pruned past the window) and `token_usage` (tokens
  per calendar month, incremented with one atomic upsert).
- The rules are pure domain code (`domain/quota.py`): a sliding-window `RateLimit` and a
  monthly `TokenBudget`. The `QuotaGate` use case checks both before a run is stored and
  charges input plus output tokens when it finishes. The API maps refusals to `429` with
  `Retry-After`.
- The client address is the socket peer, or a configured header when a proxy that overwrites
  it sits in front (`cf-connecting-ip` on Cloudflare).
- Both limits are off unless configured; the Cloudflare deploy always configures both.

## Consequences

- Check and record are separate statements: concurrent requests from one client can overshoot
  the rate limit by the number in flight, and runs in flight can overshoot the budget by their
  own tokens. Each overshoot is bounded by the step limit; a demo accepts that over a lock.
- Without `SHOOTOUT_DATABASE_URL` the deployed container keeps quotas in SQLite inside the
  container, so they reset when it sleeps (backlog item 3 moves storage to Neon).
