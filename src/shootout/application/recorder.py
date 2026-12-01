"""Shared run bookkeeping, so every harness records steps and enforces limits the same way."""

import asyncio
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import override

from shootout.application.ports import ToolBox, ToolOutcome
from shootout.domain.errors import StepLimitExceededError
from shootout.domain.messages import ToolSpec
from shootout.domain.task import Limits, Task
from shootout.domain.trajectory import JsonValue, RunResult, Step, StopReason, Usage

type Clock = Callable[[], float]
"""Monotonic seconds."""


class RunRecorder:
    """Collects the trajectory of one run while the harness works."""

    def __init__(
        self,
        task: Task,
        harness: str,
        model: str,
        limits: Limits,
        clock: Clock = time.monotonic,
        run_id: str | None = None,
    ) -> None:
        self.task = task
        self.harness = harness
        self.model = model
        self.limits = limits
        self.clock = clock
        self.run_id = run_id or str(uuid.uuid4())
        self._steps: list[Step] = []
        self._usage = Usage()
        self._turns = 0
        self._started = clock()

    @property
    def turns(self) -> int:
        return self._turns

    def begin_turn(self) -> None:
        """Call before every model request. Raises once the turn budget is spent."""
        if self._turns >= self.limits.max_turns:
            raise StepLimitExceededError(self.limits.max_turns)
        self._turns += 1

    def add_usage(self, usage: Usage) -> None:
        self._usage = self._usage + usage

    def add_step(
        self, name: str, arguments: dict[str, JsonValue], outcome: ToolOutcome, duration_ms: int
    ) -> None:
        self._steps.append(
            Step(
                index=len(self._steps),
                name=name,
                arguments=arguments,
                result=outcome.result,
                error=outcome.error,
                duration_ms=duration_ms,
            )
        )

    def finish(
        self, stop_reason: StopReason, final_answer: str = "", error: str | None = None
    ) -> RunResult:
        return RunResult(
            run_id=self.run_id,
            task_id=self.task.id,
            harness=self.harness,
            model=self.model,
            steps=tuple(self._steps),
            final_answer=final_answer,
            stop_reason=stop_reason,
            usage=self._usage,
            duration_ms=_ms(self.clock() - self._started),
            error=error,
        )


class RecordingToolBox(ToolBox):
    """Wraps a toolbox and records every call as a trajectory step."""

    def __init__(self, inner: ToolBox, recorder: RunRecorder) -> None:
        self._inner = inner
        self._recorder = recorder

    @override
    async def specs(self) -> list[ToolSpec]:
        return await self._inner.specs()

    @override
    async def call(self, name: str, arguments: dict[str, JsonValue]) -> ToolOutcome:
        started = self._recorder.clock()
        outcome = await self._inner.call(name, arguments)
        self._recorder.add_step(name, arguments, outcome, _ms(self._recorder.clock() - started))
        return outcome


async def run_within_limits(recorder: RunRecorder, body: Callable[[], Awaitable[str]]) -> RunResult:
    """Run a harness body under the run's timeout and map how it ended to a stop reason.

    `body` returns the final answer. Every adapter goes through here, so the timeout and
    the step limit end a run the same way whichever SDK is underneath.
    """
    try:
        async with asyncio.timeout(recorder.limits.timeout_s):
            answer = await body()
    except TimeoutError:
        return recorder.finish(StopReason.TIMEOUT)
    except StepLimitExceededError as exc:
        return recorder.finish(StopReason.STEP_LIMIT, error=str(exc))
    except Exception as exc:  # any harness failure becomes an `error` run
        return recorder.finish(StopReason.ERROR, error=f"{type(exc).__name__}: {exc}")
    return recorder.finish(StopReason.COMPLETED, final_answer=answer)


def _ms(seconds: float) -> int:
    return round(seconds * 1000)
