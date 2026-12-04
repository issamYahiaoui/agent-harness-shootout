"""`RunEvents` in this process only: other processes cannot stream a run started here."""

import asyncio
from collections import defaultdict
from collections.abc import AsyncGenerator
from typing import override

from shootout.application.events import EventKind, RunEvent, RunEvents


class InMemoryRunEvents(RunEvents):
    def __init__(self) -> None:
        self._history: dict[str, list[RunEvent]] = defaultdict(list)
        self._subscribers: dict[str, set[asyncio.Queue[RunEvent]]] = defaultdict(set)

    @override
    def publish(self, run_id: str, event: RunEvent) -> None:
        self._history[run_id].append(event)
        for queue in self._subscribers[run_id]:
            queue.put_nowait(event)

    @override
    async def knows(self, run_id: str) -> bool:
        return run_id in self._history

    @override
    async def forget(self, run_id: str) -> None:
        self._history.pop(run_id, None)

    @override
    async def subscribe(self, run_id: str) -> AsyncGenerator[RunEvent]:
        queue: asyncio.Queue[RunEvent] = asyncio.Queue()
        for event in self._history.get(run_id, []):
            queue.put_nowait(event)
        self._subscribers[run_id].add(queue)
        try:
            while True:
                event = await queue.get()
                yield event
                if event.kind is EventKind.FINISHED:
                    return
        finally:
            self._subscribers[run_id].discard(queue)
