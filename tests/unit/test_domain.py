import pytest

from shootout.domain.script import ScriptedCall, ScriptedTurn
from shootout.domain.task import Limits
from shootout.domain.trajectory import SCHEMA_VERSION, RunResult, Step, StopReason, Usage


def test_usage_adds_up() -> None:
    total = Usage(1, 2, 3, 0.5) + Usage(10, 20, 30, 0.25)
    assert total == Usage(11, 22, 33, 0.75)


@pytest.mark.parametrize(("max_turns", "timeout_s"), [(0, 1.0), (1, 0.0), (1, -1.0)])
def test_limits_reject_nonsense(max_turns: int, timeout_s: float) -> None:
    with pytest.raises(ValueError, match="must be"):
        Limits(max_turns=max_turns, timeout_s=timeout_s)


def test_scripted_turn_is_calls_or_answer() -> None:
    with pytest.raises(ValueError, match="either"):
        ScriptedTurn()
    with pytest.raises(ValueError, match="either"):
        ScriptedTurn(calls=(ScriptedCall("x", {}),), answer="y")


def test_run_result_serialises_as_c1() -> None:
    result = RunResult(
        run_id="r1",
        task_id="t1",
        harness="baseline",
        model="m",
        steps=(Step(0, "search", {"query": "q"}, [{"id": "a"}], None, 12),),
        final_answer="done",
        stop_reason=StopReason.COMPLETED,
        usage=Usage(5, 6, 0, 0.0),
        duration_ms=40,
        error="not exported",
    )
    assert result.to_c1() == {
        "schema_version": SCHEMA_VERSION,
        "run_id": "r1",
        "task_id": "t1",
        "harness": "baseline",
        "model": "m",
        "steps": [
            {
                "index": 0,
                "type": "tool_call",
                "name": "search",
                "arguments": {"query": "q"},
                "result": [{"id": "a"}],
                "error": None,
                "duration_ms": 12,
            }
        ],
        "final_answer": "done",
        "stop_reason": "completed",
        "usage": {"input_tokens": 5, "output_tokens": 6, "cached_tokens": 0, "cost_usd": 0.0},
        "duration_ms": 40,
    }
