import asyncio

from shootout.application.events import EventKind, RunEvent, RunEvents


async def test_late_subscriber_gets_history_then_live_events_until_finished() -> None:
    events = RunEvents()
    events.publish("r", RunEvent(EventKind.STARTED, {}))
    events.publish("r", RunEvent(EventKind.STEP, {"index": 0}))
    received: list[EventKind] = []

    async def listen() -> None:
        async for event in events.subscribe("r"):
            received.append(event.kind)

    listener = asyncio.create_task(listen())
    await asyncio.sleep(0)
    events.publish("r", RunEvent(EventKind.STEP, {"index": 1}))
    events.publish("r", RunEvent(EventKind.FINISHED, {"passed": True}))
    await asyncio.wait_for(listener, 1)
    assert received == [EventKind.STARTED, EventKind.STEP, EventKind.STEP, EventKind.FINISHED]
    assert events.knows("r")
    events.forget("r")
    assert not events.knows("r")
