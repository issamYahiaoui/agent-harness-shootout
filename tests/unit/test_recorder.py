import asyncio
from collections.abc import Iterator

import pytest

from shootout.application.ports import ToolOutcome
from shootout.application.recorder import Clock, RunRecorder, run_within_limits
from shootout.domain.checkers import ExactChecker
from shootout.domain.errors import StepLimitExceededError
from shootout.domain.task import Limits, Task
from shootout.domain.trajectory import ContextTrim, StopReason, peak_concurrency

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


def test_trims_are_recorded_against_the_turn_they_shrank() -> None:
    recorder = RunRecorder(TASK, "h", "m", Limits())
    recorder.begin_turn()
    recorder.record_trim(0, 0, 900)  # nothing left out: not a trim
    recorder.begin_turn()
    recorder.record_trim(1, 500, 900)
    recorder.begin_turn()
    recorder.record_trim(2, 1000, 950)
    result = recorder.finish(StopReason.COMPLETED, "x")
    assert result.context_trims == (ContextTrim(2, 1, 500, 900), ContextTrim(3, 2, 1000, 950))
    assert result.trimmed_exchanges == 3


def test_steps_are_indexed_and_timed_with_the_injected_clock() -> None:
    # run start, calculator start, calculator end, fetch start, fetch end, finish
    ticks = iter([0.0, 0.1, 0.103, 0.2, 0.204, 1.5])
    recorder = RunRecorder(TASK, "h", "m", Limits(), clock=fake_clock(ticks))
    calc = recorder.start_step()
    recorder.end_step(calc, "calculator", {"expression": "1"}, ToolOutcome(1))
    fetch = recorder.start_step()
    recorder.end_step(fetch, "fetch", {"path": "/x"}, ToolOutcome(None, "404"))
    result = recorder.finish(StopReason.COMPLETED, "1")
    assert [(s.index, s.name, s.error, s.started_ms, s.duration_ms) for s in result.steps] == [
        (0, "calculator", None, 100, 3),
        (1, "fetch", "404", 200, 4),
    ]
    assert result.duration_ms == 1500


def test_overlapping_steps_keep_their_start_order() -> None:
    # run start, a starts, b starts, b ends, a ends, finish
    ticks = iter([0.0, 0.010, 0.011, 0.020, 0.050, 0.1])
    recorder = RunRecorder(TASK, "h", "m", Limits(), clock=fake_clock(ticks))
    a = recorder.start_step()
    b = recorder.start_step()
    recorder.end_step(b, "fetch", {"path": "/b"}, ToolOutcome("b"))
    recorder.end_step(a, "fetch", {"path": "/a"}, ToolOutcome("a"))
    steps = recorder.finish(StopReason.COMPLETED, "ok").steps
    assert [(s.index, s.result, s.started_ms, s.ended_ms) for s in steps] == [
        (0, "a", 10, 50),
        (1, "b", 11, 20),
    ]
    assert peak_concurrency(steps) == 2


def test_calls_cut_off_are_left_out_and_the_rest_renumbered() -> None:
    ticks = iter([0.0, 0.01, 0.02, 0.03, 0.04])
    recorder = RunRecorder(TASK, "h", "m", Limits(), clock=fake_clock(ticks))
    recorder.start_step()  # never returns: the run timed out
    done = recorder.start_step()
    recorder.end_step(done, "search", {"query": "q"}, ToolOutcome([]))
    steps = recorder.finish(StopReason.TIMEOUT).steps
    assert [(s.index, s.name) for s in steps] == [(0, "search")]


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
