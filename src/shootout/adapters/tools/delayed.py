"""A tool environment that adds a fixed delay to every call.

The fixture tools answer in well under a millisecond, which hides whether a harness runs the
calls of one turn one after another or at the same time. With a known delay per call, a turn
of three calls takes about three delays when run one at a time and about one when run together,
so the difference is the harness's concurrency and nothing else.
"""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import override

from shootout.application.ports import ToolBox, ToolEnvironment, ToolOutcome
from shootout.domain.messages import ToolSpec
from shootout.domain.trajectory import JsonValue


class DelayedToolEnvironment(ToolEnvironment):
    def __init__(self, inner: ToolEnvironment, delay_s: float) -> None:
        self._inner = inner
        self._delay_s = delay_s

    @override
    def open(self) -> AbstractAsyncContextManager[ToolBox]:
        return self._open()

    @asynccontextmanager
    async def _open(self) -> AsyncGenerator[ToolBox]:
        async with self._inner.open() as tools:
            yield _DelayedToolBox(tools, self._delay_s)


class _DelayedToolBox(ToolBox):
    def __init__(self, inner: ToolBox, delay_s: float) -> None:
        self._inner = inner
        self._delay_s = delay_s

    @override
    async def specs(self) -> list[ToolSpec]:
        return await self._inner.specs()

    @override
    async def call(self, name: str, arguments: dict[str, JsonValue]) -> ToolOutcome:
        await asyncio.sleep(self._delay_s)
        return await self._inner.call(name, arguments)
