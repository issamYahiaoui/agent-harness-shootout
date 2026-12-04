# 8. Live events across replicas with Postgres `LISTEN/NOTIFY`

Status: accepted. Supersedes the live-events part of ADR 0003.

## Context

`GET /runs/{id}/events` streams a run while it happens. The events lived in an in-process hub
(ADR 0003), so only the process that started a run could stream it: behind a load balancer
with two API replicas, half the viewers saw nothing until the run finished, and a restart
mid-run lost the stream. Runs and quotas are already in Postgres (ADR 0006, ADR 0007), so it
is the one service every replica shares.

## Decision

- `RunEvents` becomes a port with two adapters: `InMemoryRunEvents` (the old hub) and
  `PostgresRunEvents`. `SHOOTOUT_LIVE_EVENTS=auto` (the default) picks Postgres when the
  database is Postgres and memory otherwise; `memory` and `postgres` force one.
- Each event is a row in `run_events` (run id, kind, JSON data). The insert and a
  `pg_notify('shootout_run_events', <run id>)` share one transaction, so a notification never
  arrives before its row is readable. The payload is only the run id: steps can exceed the
  8000-byte payload limit, and subscribers read the rows themselves.
- A subscriber reads the rows after the last id it has seen, then waits for a notification for
  its run. One listener connection per process, opened on the first subscription, fans
  notifications out to that process's subscribers. Late subscribers get the history for free:
  it is the table.
- `publish` stays synchronous and never fails a run: events are queued and written by one
  background task per process, which keeps their order and keeps database latency out of
  the timed run. A failed write is logged and dropped; the stored trajectory remains the record.
- A subscriber also re-reads every two seconds without a notification. A dropped listener
  connection (it reconnects and wakes everyone) or a connection pooler in transaction mode,
  which does not pass notifications on, then delays events instead of losing them.
- Rows are deleted 60 seconds after their run finishes, by the process that ran it. Rows older
  than an hour are deleted on the same pass, in case a process died mid-run.

## Consequences

- Any replica can stream any run, live, and a test runs two apps on one database to prove it.
- Each live event costs one insert; each process holding a subscription keeps one extra
  connection. On Neon, use the direct (non-pooled) connection string for low latency.
- SQLite has no `LISTEN`, so local runs on SQLite keep the in-memory hub; the `run_events`
  table exists there too and stays empty.
