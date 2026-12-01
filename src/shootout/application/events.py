"""Live run events, fanned out to every subscriber of a run.

Events are kept per run until the run finishes and a short while after, so a subscriber that
connects late still sees the whole run. The hub lives in one process; a run started by another
process is served from storage instead (see the API's events endpoint).
"""

import asyncio
from collections import defaultdict
from collections.abc import AsyncGenerator
from dataclasses import dataclass
from enum import StrEnum

from shootout.domain.trajectory import JsonValue


class EventKind(StrEnum):
    STARTED = "started"
    STEP = "step"
    FINISHED = "finished"


@dataclass(frozen=True, slots=True)
class RunEvent:
    kind: EventKind
    data: dict[str, JsonValue]


class RunEvents:
    def __init__(self) -> None:
        self._history: dict[str, list[RunEvent]] = defaultdict(list)
        self._subscribers: dict[str, set[asyncio.Queue[RunEvent]]] = defaultdict(set)

    def publish(self, run_id: str, event: RunEvent) -> None:
        self._history[run_id].append(event)
        for queue in self._subscribers[run_id]:
            queue.put_nowait(event)

    def knows(self, run_id: str) -> bool:
        return run_id in self._history

    def forget(self, run_id: str) -> None:
        self._history.pop(run_id, None)

    async def subscribe(self, run_id: str) -> AsyncGenerator[RunEvent]:
        """Every event of the run so far, then live ones, until the run finishes."""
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
