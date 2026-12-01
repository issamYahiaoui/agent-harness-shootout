"""The shared contract every harness adapter must pass against the scripted fake model.

New adapters are covered automatically: the suite is parameterised over the registry.
"""

import pytest

from shootout.adapters.harnesses.registry import create_harness, harness_names
from shootout.adapters.models.scripted import FAKE_MODEL_NAME, ScriptedModelSource
from shootout.adapters.tools.mcp_toolbox import McpToolEnvironment
from shootout.application.run_tasks import RunTasks
from shootout.domain.checkers import ContainsChecker
from shootout.domain.script import ScriptedTurn, answer, calls
from shootout.domain.task import Limits, Task
from shootout.domain.trajectory import StopReason
from shootout.suite.scripts import SCRIPTS
from shootout.suite.tasks import TASKS, get_task

pytestmark = pytest.mark.parametrize("harness_name", harness_names())

PROBE = Task("probe", "Probe task.", ContainsChecker(("ok",)), ())


def runner(
    harness_name: str,
    tool_env: McpToolEnvironment,
    scripts: dict[str, tuple[ScriptedTurn, ...]] = SCRIPTS,
    limits: Limits = Limits(),
    delay_s: float = 0.0,
) -> RunTasks:
    harness = create_harness(harness_name, ScriptedModelSource(scripts, delay_s=delay_s))
    return RunTasks(harness, tool_env, limits)


async def test_solves_every_task(harness_name: str, tool_env: McpToolEnvironment) -> None:
    runs = await runner(harness_name, tool_env).run_all(TASKS)
    for task, run in zip(TASKS, runs, strict=True):
        result = run.result
        assert run.passed, (task.id, result.stop_reason, result.error, result.final_answer)
        assert [step.name for step in result.steps] == list(task.expected_tools)
        assert all(step.error is None for step in result.steps), task.id
        assert (result.harness, result.model, result.task_id) == (
            harness_name,
            FAKE_MODEL_NAME,
            task.id,
        )
        assert result.usage.input_tokens > 0
        assert result.usage.output_tokens > 0


async def test_records_real_tool_results(harness_name: str, tool_env: McpToolEnvironment) -> None:
    run = await runner(harness_name, tool_env).run_one(get_task("fetch-calc-order-total"))
    steps = run.result.steps
    assert [s.index for s in steps] == [0, 1, 2]
    assert isinstance(steps[0].result, dict)
    assert steps[0].result["id"] == "A100"
    assert steps[2].arguments == {"expression": "3 * 19.5 + 2 * 42.25"}
    assert steps[2].result == 143
    assert all(s.duration_ms >= 0 for s in steps)


@pytest.mark.parametrize(("max_turns", "steps_run"), [(1, 1), (2, 4), (3, 5)])
async def test_step_limit_counts_model_turns(
    harness_name: str, tool_env: McpToolEnvironment, max_turns: int, steps_run: int
) -> None:
    """open-orders-audit needs 5 turns; with fewer it stops after `max_turns` turns' tools."""
    limits = Limits(max_turns=max_turns)
    run = await runner(harness_name, tool_env, limits=limits).run_one(get_task("open-orders-audit"))
    assert run.result.stop_reason is StopReason.STEP_LIMIT
    assert not run.passed
    assert len(run.result.steps) == steps_run
    assert run.result.final_answer == ""


async def test_exactly_enough_turns_completes(
    harness_name: str, tool_env: McpToolEnvironment
) -> None:
    limits = Limits(max_turns=5)
    run = await runner(harness_name, tool_env, limits=limits).run_one(get_task("open-orders-audit"))
    assert run.result.stop_reason is StopReason.COMPLETED
    assert run.passed


async def test_timeout_stops_the_run(harness_name: str, tool_env: McpToolEnvironment) -> None:
    limits = Limits(timeout_s=0.15)
    run = await runner(harness_name, tool_env, limits=limits, delay_s=0.1).run_one(
        get_task("notebook-roundtrip")
    )
    assert run.result.stop_reason is StopReason.TIMEOUT
    assert not run.passed
    assert len(run.result.steps) == 1
    assert 100 <= run.result.duration_ms < 1000


async def test_tool_errors_are_recorded_and_fed_back(
    harness_name: str, tool_env: McpToolEnvironment
) -> None:
    script = (
        calls(("notebook_read", {"key": "missing"})),
        calls(("calculator", {"expression": "1 / 0"})),
        answer("ok, both failed"),
    )
    run = await runner(harness_name, tool_env, scripts={"probe": script}).run_one(PROBE)
    assert run.passed
    errors = [step.error for step in run.result.steps]
    assert errors[0] is not None
    assert "no note" in errors[0]
    assert errors[1] is not None
    assert "division by zero" in errors[1]


async def test_model_failure_ends_in_error(harness_name: str, tool_env: McpToolEnvironment) -> None:
    run = await runner(harness_name, tool_env, scripts={}).run_one(PROBE)
    assert run.result.stop_reason is StopReason.ERROR
    assert run.result.error is not None
    assert "ScriptExhaustedError" in run.result.error


async def test_exports_c1(harness_name: str, tool_env: McpToolEnvironment) -> None:
    run = await runner(harness_name, tool_env).run_one(get_task("search-founder"))
    document = run.result.to_c1()
    assert document["schema_version"] == "1"
    assert document["stop_reason"] == "completed"
    assert document["steps"][0]["type"] == "tool_call"
    assert set(document) == {
        "schema_version",
        "run_id",
        "task_id",
        "harness",
        "model",
        "steps",
        "final_answer",
        "stop_reason",
        "usage",
        "duration_ms",
    }
