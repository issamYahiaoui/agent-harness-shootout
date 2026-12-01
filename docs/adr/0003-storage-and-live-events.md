# 3. Runs stored as C1 documents; live events from an in-process hub

Status: accepted (M4)

## Context

The API starts runs in the background, streams their steps while they happen, and serves a
leaderboard that must regenerate from stored runs with one command. Python repos use
SQLAlchemy 2 and Alembic (STANDARDS 4.2); the target database is Postgres.

## Decision

- One `runs` table: identity, status, timestamps, the pass flag, and the whole trajectory as a
  C1 document in a JSONB column (JSON on SQLite). C1 is already the contract other tools
  read, so storing it as-is avoids a second schema for steps. The document is validated with
  the Pydantic C1 model on the way in and on the way out.
- The repository pattern hides SQLAlchemy behind the `RunRepository` port. SQLite
  (`aiosqlite`) is the zero-setup default for local use and tests; Postgres (`psycopg` 3)
  runs in compose and CI. The same Alembic migrations serve both.
- The leaderboard is a pure function in the domain over stored runs (`domain/scoring.py`).
  `GET /leaderboard` and `shootout leaderboard` both call it, so they cannot disagree.
- Live events go through `RunEvents`, an in-memory publish/subscribe hub. `ObservedToolBox`
  publishes a `step` per tool call, independently of which harness runs. A subscriber that
  connects late gets the history first. A run the current process did not start (after a
  restart, or on another replica) is replayed from its stored trajectory.
- The stream is Server-Sent Events through FastAPI's `EventSourceResponse`. This is a run
  monitor, not a chat UI, so the AI SDK UI message stream (C3) does not apply.

## Consequences

- No cross-replica live streaming: a second API replica serves finished runs only. A broker
  (Postgres `LISTEN/NOTIFY`) would lift that, and is on the backlog.
- Querying inside steps means JSONB operators; nothing needs that yet.
