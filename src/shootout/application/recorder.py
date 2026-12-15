"""Shared run bookkeeping, so every harness records steps and enforces limits the same way."""

import asyncio
import dataclasses
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import override

from shootout.application.ports import ToolBox, ToolOutcome
from shootout.domain.errors import StepLimitExceededError
from shootout.domain.messages import ToolSpec
from shootout.domain.task import Limits, Task
from shootout.domain.trajectory import (
    ContextTrim,
    JsonValue,
    RunResult,
    Step,
    StopReason,
    Usage,
)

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
        self._steps: list[Step | None] = []
        """One slot per tool call, in the order the calls started; `None` while running."""
        self._starts: list[float] = []
        self._usage = Usage()
        self._trims: list[ContextTrim] = []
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

    def record_trim(self, exchanges: int, chars: int, kept_chars: int) -> None:
        """The request of the current turn leaves `exchanges` old tool exchanges out."""
        if exchanges:
            self._trims.append(ContextTrim(self._turns, exchanges, chars, kept_chars))

    def start_step(self) -> int:
        """Reserve the next step for a call that starts now; returns its slot.

        Steps are numbered in the order calls start, not finish, so concurrent calls keep the
        order the harness started them in.
        """
        self._steps.append(None)
        self._starts.append(self.clock())
        return len(self._steps) - 1

    def end_step(
        self, slot: int, name: str, arguments: dict[str, JsonValue], outcome: ToolOutcome
    ) -> None:
        # Both ends are rounded as offsets from the run start, so a call that starts as another
        # ends never looks like it overlapped it.
        started_ms = _ms(self._starts[slot] - self._started)
        ended_ms = _ms(self.clock() - self._started)
        self._steps[slot] = Step(
            index=slot,
            name=name,
            arguments=arguments,
            result=outcome.result,
            error=outcome.error,
            duration_ms=ended_ms - started_ms,
            started_ms=started_ms,
        )

    def finish(
        self, stop_reason: StopReason, final_answer: str = "", error: str | None = None
    ) -> RunResult:
        return RunResult(
            run_id=self.run_id,
            task_id=self.task.id,
            harness=self.harness,
            model=self.model,
            steps=self._finished_steps(),
            final_answer=final_answer,
            stop_reason=stop_reason,
            usage=self._usage,
            duration_ms=_ms(self.clock() - self._started),
            error=error,
            context_trims=tuple(self._trims),
        )

    def _finished_steps(self) -> tuple[Step, ...]:
        """Steps whose call returned, numbered from 0. Calls cut off by a timeout are left out."""
        done = [step for step in self._steps if step is not None]
        return tuple(dataclasses.replace(step, index=i) for i, step in enumerate(done))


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
        slot = self._recorder.start_step()
        outcome = await self._inner.call(name, arguments)
        self._recorder.end_step(slot, name, arguments, outcome)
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
