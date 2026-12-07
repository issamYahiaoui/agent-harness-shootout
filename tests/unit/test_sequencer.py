import asyncio

from shootout.application.sequencer import TurnSequencer
from shootout.domain.task import ToolExecution


async def test_calls_run_in_announced_order_even_when_started_backwards() -> None:
    sequencer = TurnSequencer()
    sequencer.expect(["a", "b", "c"])
    finished: list[str] = []

    async def call(call_id: str, delay: float) -> None:
        async with sequencer.turn_of(call_id):
            await asyncio.sleep(delay)
            finished.append(call_id)

    await asyncio.gather(call("c", 0), call("b", 0.01), call("a", 0.02))
    assert finished == ["a", "b", "c"]


async def test_unannounced_calls_run_immediately() -> None:
    sequencer = TurnSequencer()
    async with sequencer.turn_of("x"):
        pass


async def test_identical_keys_take_successive_positions() -> None:
    sequencer = TurnSequencer()
    sequencer.expect(["same", "same"])
    finished: list[int] = []

    async def call(number: int) -> None:
        async with sequencer.turn_of("same"):
            finished.append(number)

    await asyncio.gather(call(1), call(2))
    assert finished == [1, 2]


async def test_parallel_execution_lets_every_call_through_at_once() -> None:
    sequencer = TurnSequencer(ToolExecution.PARALLEL)
    sequencer.expect(["a", "b"])
    running = 0
    peak = 0

    async def call(call_id: str) -> None:
        nonlocal running, peak
        async with sequencer.turn_of(call_id):
            running += 1
            peak = max(peak, running)
            await asyncio.sleep(0.01)
            running -= 1

    await asyncio.gather(call("b"), call("a"))
    assert peak == 2
