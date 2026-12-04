"""Every `RunEvents` adapter passes the same tests; Postgres only when a test database is set."""

import asyncio
from collections.abc import AsyncGenerator, Generator

import pytest

from shootout.adapters.events.memory import InMemoryRunEvents
from shootout.adapters.events.postgres import PostgresRunEvents
from shootout.adapters.persistence.database import create_engine
from shootout.application.events import EventKind, RunEvent, RunEvents
from tests.conftest import POSTGRES_URL, migrated_postgres


@pytest.fixture(params=["memory", "postgres"])
def backend(request: pytest.FixtureRequest) -> Generator[str | None]:
    """None for the in-memory hub, else the URL of a migrated, empty Postgres database."""
    if request.param == "memory":
        yield None
        return
    if POSTGRES_URL is None:
        pytest.skip("needs SHOOTOUT_TEST_POSTGRES_URL")
    with migrated_postgres(POSTGRES_URL) as url:
        yield url


@pytest.fixture
async def events(backend: str | None) -> AsyncGenerator[RunEvents]:
    if backend is None:
        yield InMemoryRunEvents()
        return
    engine = create_engine(backend)
    adapter = PostgresRunEvents(engine, poll_s=0.5)
    yield adapter
    await adapter.close()
    await engine.dispose()


async def collect(events: RunEvents, run_id: str) -> list[RunEvent]:
    return [event async for event in events.subscribe(run_id)]


async def test_late_subscriber_gets_history_then_live_events_until_finished(
    events: RunEvents,
) -> None:
    events.publish("r", RunEvent(EventKind.STARTED, {}))
    events.publish("r", RunEvent(EventKind.STEP, {"index": 0}))
    listener = asyncio.create_task(collect(events, "r"))
    await asyncio.sleep(0.05)
    events.publish("r", RunEvent(EventKind.STEP, {"index": 1}))
    events.publish("r", RunEvent(EventKind.FINISHED, {"passed": True}))
    received = await asyncio.wait_for(listener, 5)
    assert [event.kind for event in received] == [
        EventKind.STARTED,
        EventKind.STEP,
        EventKind.STEP,
        EventKind.FINISHED,
    ]
    assert received[2].data == {"index": 1}
    assert await events.knows("r")
    await events.forget("r")
    assert not await events.knows("r")


async def test_runs_do_not_see_each_others_events(events: RunEvents) -> None:
    events.publish("a", RunEvent(EventKind.STEP, {"run": "a"}))
    events.publish("b", RunEvent(EventKind.FINISHED, {"run": "b"}))
    events.publish("a", RunEvent(EventKind.FINISHED, {"run": "a"}))
    received = await asyncio.wait_for(collect(events, "a"), 5)
    assert [event.data for event in received] == [{"run": "a"}, {"run": "a"}]
    assert not await events.knows("c")


async def test_a_subscriber_in_another_process_streams_live_events(
    backend: str | None,
) -> None:
    """Two adapters on one database stand in for two replicas."""
    if backend is None:
        pytest.skip("the in-memory hub serves its own process only")
    publisher_engine, subscriber_engine = create_engine(backend), create_engine(backend)
    publisher = PostgresRunEvents(publisher_engine)
    # A poll longer than the test: only a notification can deliver the live events in time.
    subscriber = PostgresRunEvents(subscriber_engine, poll_s=30)
    try:
        publisher.publish("r", RunEvent(EventKind.STARTED, {}))
        await publisher.knows("r")  # stored
        listener = asyncio.create_task(collect(subscriber, "r"))
        await asyncio.sleep(0.5)
        assert not listener.done()
        publisher.publish("r", RunEvent(EventKind.STEP, {"index": 0}))
        publisher.publish("r", RunEvent(EventKind.FINISHED, {"passed": True}))
        received = await asyncio.wait_for(listener, 5)
        assert [event.kind for event in received] == [
            EventKind.STARTED,
            EventKind.STEP,
            EventKind.FINISHED,
        ]
    finally:
        for adapter, engine in ((publisher, publisher_engine), (subscriber, subscriber_engine)):
            await adapter.close()
            await engine.dispose()
