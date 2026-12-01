import asyncio
from collections.abc import Iterator

import pytest

from shootout.application.ports import ToolOutcome
from shootout.application.recorder import Clock, RunRecorder, run_within_limits
from shootout.domain.checkers import ExactChecker
from shootout.domain.errors import StepLimitExceededError
from shootout.domain.task import Limits, Task
from shootout.domain.trajectory import StopReason

TASK = Task("t", "prompt", ExactChecker("x"), ())


def fake_clock(ticks: Iterator[float]) -> Clock:
    return lambda: next(ticks)


def test_turn_budget_is_enforced() -> None:
    recorder = RunRecorder(TASK, "h", "m", Limits(max_turns=2))
    recorder.begin_turn()
    recorder.begin_turn()
    with pytest.raises(StepLimitExceededError):
        recorder.begin_turn()
    assert recorder.turns == 2


def test_steps_are_indexed_and_timed_with_the_injected_clock() -> None:
    recorder = RunRecorder(TASK, "h", "m", Limits(), clock=fake_clock(iter([0.0, 1.5])))
    recorder.add_step("calculator", {"expression": "1"}, ToolOutcome(1), duration_ms=3)
    recorder.add_step("fetch", {"path": "/x"}, ToolOutcome(None, "404"), duration_ms=4)
    result = recorder.finish(StopReason.COMPLETED, "1")
    assert [(s.index, s.name, s.error) for s in result.steps] == [
        (0, "calculator", None),
        (1, "fetch", "404"),
    ]
    assert result.duration_ms == 1500


async def test_run_within_limits_maps_each_ending() -> None:
    def recorder(limits: Limits = Limits()) -> RunRecorder:
        return RunRecorder(TASK, "h", "m", limits)

    async def answer() -> str:
        return "x"

    async def too_many_turns() -> str:
        raise StepLimitExceededError(1)

    async def slow() -> str:
        await asyncio.sleep(1)
        return "late"

    async def broken() -> str:
        raise RuntimeError("boom")

    done = await run_within_limits(recorder(), answer)
    assert (done.stop_reason, done.final_answer) == (StopReason.COMPLETED, "x")
    assert (await run_within_limits(recorder(), too_many_turns)).stop_reason is (
        StopReason.STEP_LIMIT
    )
    timed_out = await run_within_limits(recorder(Limits(timeout_s=0.01)), slow)
    assert timed_out.stop_reason is StopReason.TIMEOUT
    failed = await run_within_limits(recorder(), broken)
    assert (failed.stop_reason, failed.error) == (StopReason.ERROR, "RuntimeError: boom")
