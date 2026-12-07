"""Run the tool calls of one model turn in the order the model listed them.

Some SDKs start every tool call of a turn at once. Recording them in completion order would
make trajectories depend on timing, so their adapters wrap each call in `turn_of(key)`:
a call waits until every call listed before it in the same turn has finished. The key is the
call id when the SDK passes it to the tool, or the tool name and arguments when it does not;
identical keys in one turn take their positions first come, first served.

Built for `ToolExecution.PARALLEL`, the sequencer lets every call through at once, so the
adapter keeps one code path and the SDK's own concurrency is what gets measured.
"""

import asyncio
from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager

from shootout.domain.task import ToolExecution


class TurnSequencer:
    def __init__(self, execution: ToolExecution = ToolExecution.SEQUENTIAL) -> None:
        self._parallel = execution is ToolExecution.PARALLEL
        self._order: list[str | None] = []
        self._done = 0
        self._changed = asyncio.Condition()

    def expect(self, keys: Sequence[str]) -> None:
        """Declare the calls of a new turn, in the order the model asked for them."""
        self._order = list(keys)
        self._done = 0

    @asynccontextmanager
    async def turn_of(self, key: str) -> AsyncGenerator[None]:
        if self._parallel or key not in self._order:  # nothing to wait for
            yield
            return
        position = self._order.index(key)
        self._order[position] = None  # claimed
        async with self._changed:
            await self._changed.wait_for(lambda: self._done >= position)
        try:
            yield
        finally:
            async with self._changed:
                self._done += 1
                self._changed.notify_all()
