"""`RunEvents` in Postgres, so any replica can stream a run that another replica started.

Each event is a row in `run_events`, written in the background so a run never waits for it.
The same transaction sends `NOTIFY` on one channel with the run id; every process listening
there wakes the subscribers of that run, and they read the rows they have not seen yet. A
subscriber also re-reads every few seconds, so a missed notification (a dropped listener
connection, or a connection pooler that does not pass notifications on) only delays events.
"""

import asyncio
import logging
from collections import defaultdict
from collections.abc import AsyncGenerator
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from typing import Any, override

import psycopg
from sqlalchemy import delete, func, insert, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from shootout.adapters.persistence.tables import RunEventRow
from shootout.application.events import EventKind, RunEvent, RunEvents

log = logging.getLogger("shootout")

CHANNEL = "shootout_run_events"
POLL_S = 2.0
"""How often a subscriber re-reads without a notification."""
RECONNECT_S = 1.0
STALE_AFTER = timedelta(hours=1)
"""Events of runs whose process died before forgetting them are dropped after this long."""
CLOSE_TIMEOUT_S = 5.0


class PostgresRunEvents(RunEvents):
    def __init__(self, engine: AsyncEngine, *, poll_s: float = POLL_S) -> None:
        self._engine = engine
        self._conninfo = engine.url.set(drivername="postgresql").render_as_string(
            hide_password=False
        )
        self._poll_s = poll_s
        self._pending: asyncio.Queue[tuple[str, RunEvent]] = asyncio.Queue()
        self._writer: asyncio.Task[None] | None = None
        self._listener: asyncio.Task[None] | None = None
        self._listening = asyncio.Event()
        self._waiters: dict[str, set[asyncio.Event]] = defaultdict(set)

    @override
    def publish(self, run_id: str, event: RunEvent) -> None:
        self._pending.put_nowait((run_id, event))
        if self._writer is None or self._writer.done():
            self._writer = asyncio.create_task(self._write_pending())

    @override
    async def knows(self, run_id: str) -> bool:
        await self._pending.join()
        async with self._engine.connect() as connection:
            query = select(RunEventRow.id).where(RunEventRow.run_id == run_id).limit(1)
            return (await connection.execute(query)).first() is not None

    @override
    async def forget(self, run_id: str) -> None:
        await self._pending.join()
        stale = datetime.now(UTC) - STALE_AFTER
        async with self._engine.begin() as connection:
            await connection.execute(
                delete(RunEventRow).where(
                    or_(RunEventRow.run_id == run_id, RunEventRow.created_at < stale)
                )
            )

    @override
    async def subscribe(self, run_id: str) -> AsyncGenerator[RunEvent]:
        await self._pending.join()  # this process's own events are readable first
        await self._start_listening()
        wake = asyncio.Event()
        self._waiters[run_id].add(wake)
        try:
            seen = 0
            while True:
                wake.clear()
                for row_id, event in await self._read(run_id, after=seen):
                    seen = row_id
                    yield event
                    if event.kind is EventKind.FINISHED:
                        return
                with suppress(TimeoutError):
                    await asyncio.wait_for(wake.wait(), self._poll_s)
        finally:
            self._waiters[run_id].discard(wake)
            if not self._waiters[run_id]:
                del self._waiters[run_id]

    @override
    async def close(self) -> None:
        with suppress(TimeoutError):
            await asyncio.wait_for(self._pending.join(), CLOSE_TIMEOUT_S)
        for task in (self._writer, self._listener):
            if task is not None:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

    async def _write_pending(self) -> None:
        while True:
            run_id, event = await self._pending.get()
            try:
                await self._insert(run_id, event)
            except SQLAlchemyError:
                log.warning("live event of run %s not stored", run_id, exc_info=True)
            finally:
                self._pending.task_done()

    async def _insert(self, run_id: str, event: RunEvent) -> None:
        async with self._engine.begin() as connection:
            await connection.execute(
                insert(RunEventRow).values(
                    run_id=run_id,
                    kind=event.kind.value,
                    data=event.data,
                    created_at=datetime.now(UTC),
                )
            )
            # Delivered when the transaction commits, so the row is readable by then.
            await connection.execute(select(func.pg_notify(CHANNEL, run_id)))

    async def _read(self, run_id: str, after: int) -> list[tuple[int, RunEvent]]:
        query = (
            select(RunEventRow.id, RunEventRow.kind, RunEventRow.data)
            .where(RunEventRow.run_id == run_id, RunEventRow.id > after)
            .order_by(RunEventRow.id)
        )
        async with self._engine.connect() as connection:
            rows = (await connection.execute(query)).all()
        return [(row.id, RunEvent(EventKind(row.kind), _as_data(row.data))) for row in rows]

    async def _start_listening(self) -> None:
        if self._listener is None or self._listener.done():
            self._listener = asyncio.create_task(self._listen())
        # Without the LISTEN in place a subscriber still sees events, one poll later.
        with suppress(TimeoutError):
            await asyncio.wait_for(self._listening.wait(), self._poll_s)

    async def _listen(self) -> None:
        while True:
            try:
                async with await psycopg.AsyncConnection.connect(
                    self._conninfo, autocommit=True
                ) as connection:
                    await connection.execute("LISTEN shootout_run_events")
                    self._listening.set()
                    self._wake_all()  # anything sent while no connection was listening
                    async for notify in connection.notifies():
                        self._wake(notify.payload)
            except psycopg.Error:
                log.warning("run events listener lost its connection", exc_info=True)
            self._listening.clear()
            await asyncio.sleep(RECONNECT_S)

    def _wake(self, run_id: str) -> None:
        for wake in self._waiters.get(run_id, ()):
            wake.set()

    def _wake_all(self) -> None:
        for waiters in self._waiters.values():
            for wake in waiters:
                wake.set()


def _as_data(value: Any) -> dict[str, Any]:  # Any: a JSON column reads back untyped
    return dict(value)
