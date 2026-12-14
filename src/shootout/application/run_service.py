"""Use case: start a run in the background, stream its steps, and store the result."""

import asyncio
import uuid
from collections.abc import AsyncGenerator, Callable, Coroutine
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any, override

from shootout.application.events import EventKind, RunEvent, RunEvents
from shootout.application.ports import (
    AgentHarness,
    HarnessFactory,
    NoRunObserver,
    RunObserver,
    RunRepository,
    ToolBox,
    ToolEnvironment,
    ToolOutcome,
)
from shootout.application.quota import QuotaGate
from shootout.domain.messages import ToolSpec
from shootout.domain.scoring import (
    RunRecord,
    ScoredRun,
    Standing,
    TaskStanding,
    leaderboard,
    leaderboard_by_task,
    score,
)
from shootout.domain.task import Limits, Task
from shootout.domain.trajectory import JsonValue

type Spawn = Callable[[Coroutine[Any, Any, None]], object]
"""Schedules a coroutine to run in the background."""

EVENT_RETENTION_S = 60.0
"""How long finished runs keep their events in memory for late subscribers."""


class ObservedToolBox(ToolBox):
    """Publishes a `step` event after every tool call."""

    def __init__(self, inner: ToolBox, publish: Callable[[RunEvent], None]) -> None:
        self._inner = inner
        self._publish = publish
        self._index = 0

    @override
    async def specs(self) -> list[ToolSpec]:
        return await self._inner.specs()

    @override
    async def call(self, name: str, arguments: dict[str, JsonValue]) -> ToolOutcome:
        outcome = await self._inner.call(name, arguments)
        data: dict[str, JsonValue] = {
            "index": self._index,
            "name": name,
            "arguments": arguments,
            "result": outcome.result,
            "error": outcome.error,
        }
        self._index += 1
        self._publish(RunEvent(EventKind.STEP, data))
        return outcome


class RunService:
    def __init__(
        self,
        harness_for: HarnessFactory,
        task_for: Callable[[str], Task],
        tools: ToolEnvironment,
        runs: RunRepository,
        events: RunEvents,
        spawn: Spawn | None = None,
        observer: RunObserver | None = None,
        quota: QuotaGate | None = None,
    ) -> None:
        self._quota = quota
        self._observer = observer or NoRunObserver()
        self._harness_for = harness_for
        self._task_for = task_for
        self._tools = tools
        self._runs = runs
        self._events = events
        self._spawn = spawn or self._spawn_task
        self._background: set[asyncio.Task[None]] = set()

    async def start(
        self,
        harness_name: str,
        task_id: str,
        limits: Limits,
        client: str = "local",
        model: str | None = None,
    ) -> RunRecord:
        """Raises `UnknownHarnessError`, `UnknownModelError` or `UnknownTaskError`, then
        `RateLimitedError` or `BudgetExhaustedError` from the quotas, before anything is stored.
        `model` picks a model other than the configured one, e.g. `scripted`."""
        harness = self._harness_for(harness_name, model)
        task = self._task_for(task_id)
        if self._quota is not None:
            await self._quota.admit(client)
        record = RunRecord(str(uuid.uuid4()), harness.name, task.id, datetime.now(UTC))
        await self._runs.add(record)
        self._events.publish(
            record.id, RunEvent(EventKind.STARTED, {"harness": harness.name, "task_id": task.id})
        )
        self._spawn(self._execute_in_background(record, harness, task, limits))
        return record

    async def execute(self, harness_name: str, task_id: str, limits: Limits) -> ScoredRun:
        """Run to completion in the foreground and store the result (used by the CLI)."""
        harness = self._harness_for(harness_name)
        task = self._task_for(task_id)
        record = RunRecord(str(uuid.uuid4()), harness.name, task.id, datetime.now(UTC))
        await self._runs.add(record)
        return await self._execute(record, harness, task, limits)

    async def get(self, record_id: str) -> RunRecord | None:
        return await self._runs.get(record_id)

    async def is_live(self, record_id: str) -> bool:
        return await self._events.knows(record_id)

    def events(self, record_id: str) -> AsyncGenerator[RunEvent]:
        return self._events.subscribe(record_id)

    async def leaderboard(self) -> list[Standing]:
        return leaderboard(await self._runs.finished())

    async def leaderboard_by_task(self) -> list[TaskStanding]:
        return leaderboard_by_task(await self._runs.finished())

    async def _execute_in_background(
        self, record: RunRecord, harness: AgentHarness, task: Task, limits: Limits
    ) -> None:
        await self._execute(record, harness, task, limits)

    async def _execute(
        self, record: RunRecord, harness: AgentHarness, task: Task, limits: Limits
    ) -> ScoredRun:
        def publish(event: RunEvent) -> None:
            self._events.publish(record.id, event)

        async with self._tools.open() as toolbox:
            result = await harness.run(task, ObservedToolBox(toolbox, publish), limits)
        scored = score(task, replace(result, run_id=record.id))
        # Charge before the run shows as finished, so nobody who sees it finished can start
        # another run on a budget it has already spent.
        if self._quota is not None:
            await self._quota.charge(result.usage)
        await self._runs.finish(record.id, scored)
        self._observer.run_scored(task, scored)
        publish(RunEvent(EventKind.FINISHED, {"passed": scored.passed}))
        asyncio.get_running_loop().call_later(
            EVENT_RETENTION_S, lambda: self._spawn(self._events.forget(record.id))
        )
        return scored

    def _spawn_task(self, coroutine: Coroutine[Any, Any, None]) -> object:
        task = asyncio.create_task(coroutine)
        self._background.add(task)  # keep a reference until it finishes
        task.add_done_callback(self._background.discard)
        return task
