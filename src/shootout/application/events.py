"""Live run events: the port the run service publishes to and the API streams from.

A subscriber that connects late still sees the whole run: events are kept until a short while
after the run finishes. Where they are kept decides which processes can stream a run; see the
adapters in `shootout.adapters.events`.
"""

from abc import ABC, abstractmethod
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


class RunEvents(ABC):
    @abstractmethod
    def publish(self, run_id: str, event: RunEvent) -> None:
        """Never blocks and never raises: a run must not slow down or fail for its viewers."""

    @abstractmethod
    async def knows(self, run_id: str) -> bool:
        """True while the run's events are kept, so `subscribe` can stream it."""

    @abstractmethod
    async def forget(self, run_id: str) -> None: ...

    @abstractmethod
    def subscribe(self, run_id: str) -> AsyncGenerator[RunEvent]:
        """Every event of the run so far, then live ones, until the run finishes."""

    async def close(self) -> None:
        """Release connections and wait for pending events to be kept."""
        return None
