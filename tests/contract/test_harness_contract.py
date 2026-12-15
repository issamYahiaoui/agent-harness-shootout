"""The shared contract every harness adapter must pass against the scripted fake model.

New adapters are covered automatically: the suite is parameterised over the registry, and every
test runs with the tool calls of a turn executed one at a time and concurrently.
"""

import pytest

from shootout.adapters.export.c1 import export_c1
from shootout.adapters.harnesses.baseline import DEFAULT_CONTEXT_BUDGET_CHARS
from shootout.adapters.harnesses.registry import create_harness, harness_names
from shootout.adapters.models.scripted import FAKE_MODEL_NAME, ScriptedModelSource
from shootout.adapters.tools.delayed import DelayedToolEnvironment
from shootout.adapters.tools.mcp_toolbox import McpToolEnvironment
from shootout.application.run_tasks import RunTasks
from shootout.domain.checkers import ContainsChecker
from shootout.domain.script import ScriptedTurn, answer, calls
from shootout.domain.task import Limits, Task, ToolExecution
from shootout.domain.trajectory import StopReason, peak_concurrency
from shootout.suite.scripts import SCRIPTS
from shootout.suite.tasks import RECOVERY_TASKS, TASKS, get_task

pytestmark = [
    pytest.mark.parametrize("harness_name", harness_names()),
    pytest.mark.parametrize("tool_execution", list(ToolExecution)),
]

TEARDOWN_ALLOWANCE_MS = {"claude-agent": 8000}
"""How long a harness may take to wind down after its timeout fires. The Claude Agent SDK
closes the CLI's stdin and waits for it to exit (about five seconds) before it kills it."""
DEFAULT_TEARDOWN_ALLOWANCE_MS = 1500

PROBE = Task("probe", "Probe task.", ContainsChecker(("ok",)), ())


def runner(
    harness_name: str,
    tool_execution: ToolExecution,
    tool_env: McpToolEnvironment | DelayedToolEnvironment,
    scripts: dict[str, tuple[ScriptedTurn, ...]] = SCRIPTS,
    limits: Limits = Limits(),
    stall_at_turn: int | None = None,
) -> RunTasks:
    models = ScriptedModelSource(scripts, stall_at_turn=stall_at_turn)
    harness = create_harness(harness_name, models, tool_execution)
    return RunTasks(harness, tool_env, limits)


async def test_solves_every_task(
    harness_name: str, tool_execution: ToolExecution, tool_env: McpToolEnvironment
) -> None:
    runs = await runner(harness_name, tool_execution, tool_env).run_all(TASKS)
    for task, run in zip(TASKS, runs, strict=True):
        result = run.result
        assert run.passed, (task.id, result.stop_reason, result.error, result.final_answer)
        assert [step.name for step in result.steps] == list(task.expected_tools)
        failed = [step.index for step in result.steps if step.error is not None]
        assert failed == list(task.failing_steps), (task.id, failed)
        assert (result.harness, result.model, result.task_id) == (
            harness_name,
            FAKE_MODEL_NAME,
            task.id,
        )
        assert result.usage.input_tokens > 0
        assert result.usage.output_tokens > 0


async def test_records_real_tool_results(
    harness_name: str, tool_execution: ToolExecution, tool_env: McpToolEnvironment
) -> None:
    run = await runner(harness_name, tool_execution, tool_env).run_one(
        get_task("fetch-calc-order-total")
    )
    steps = run.result.steps
    assert [s.index for s in steps] == [0, 1, 2]
    assert isinstance(steps[0].result, dict)
    assert steps[0].result["id"] == "A100"
    assert steps[2].arguments == {"expression": "3 * 19.5 + 2 * 42.25"}
    assert steps[2].result == 143
    assert all(s.duration_ms >= 0 for s in steps)


@pytest.mark.parametrize(("max_turns", "steps_run"), [(1, 1), (2, 4), (3, 5)])
async def test_step_limit_counts_model_turns(
    harness_name: str,
    tool_execution: ToolExecution,
    tool_env: McpToolEnvironment,
    max_turns: int,
    steps_run: int,
) -> None:
    """open-orders-audit needs 5 turns; with fewer it stops after `max_turns` turns' tools."""
    limits = Limits(max_turns=max_turns)
    run = await runner(harness_name, tool_execution, tool_env, limits=limits).run_one(
        get_task("open-orders-audit")
    )
    assert run.result.stop_reason is StopReason.STEP_LIMIT
    assert not run.passed
    assert len(run.result.steps) == steps_run
    assert run.result.final_answer == ""


async def test_exactly_enough_turns_completes(
    harness_name: str, tool_execution: ToolExecution, tool_env: McpToolEnvironment
) -> None:
    limits = Limits(max_turns=5)
    run = await runner(harness_name, tool_execution, tool_env, limits=limits).run_one(
        get_task("open-orders-audit")
    )
    assert run.result.stop_reason is StopReason.COMPLETED
    assert run.passed


async def test_timeout_stops_the_run(
    harness_name: str, tool_execution: ToolExecution, tool_env: McpToolEnvironment
) -> None:
    """The model answers turn 1, then hangs; the timeout ends the run with the first step kept.

    The timeout leaves room for the slowest harness to start (the Claude Code CLI takes
    about half a second), so every harness reaches the stall before the deadline.
    """
    limits = Limits(timeout_s=2.5)
    run = await runner(
        harness_name, tool_execution, tool_env, limits=limits, stall_at_turn=2
    ).run_one(get_task("notebook-roundtrip"))
    assert run.result.stop_reason is StopReason.TIMEOUT
    assert not run.passed
    assert len(run.result.steps) == 1
    allowance = TEARDOWN_ALLOWANCE_MS.get(harness_name, DEFAULT_TEARDOWN_ALLOWANCE_MS)
    assert 2500 <= run.result.duration_ms < 2500 + allowance


async def test_tool_errors_are_recorded_and_fed_back(
    harness_name: str, tool_execution: ToolExecution, tool_env: McpToolEnvironment
) -> None:
    script = (
        calls(("notebook_read", {"key": "missing"})),
        calls(("calculator", {"expression": "1 / 0"})),
        answer("ok, both failed"),
    )
    run = await runner(harness_name, tool_execution, tool_env, scripts={"probe": script}).run_one(
        PROBE
    )
    assert run.passed
    errors = [step.error for step in run.result.steps]
    assert errors[0] is not None
    assert "no note" in errors[0]
    assert errors[1] is not None
    assert "division by zero" in errors[1]


@pytest.mark.parametrize("task", RECOVERY_TASKS, ids=[t.id for t in RECOVERY_TASKS])
async def test_recovers_from_a_failing_tool_call(
    harness_name: str, tool_execution: ToolExecution, tool_env: McpToolEnvironment, task: Task
) -> None:
    """The failing call is recorded with its error, the run goes on, and the retry succeeds."""
    run = await runner(harness_name, tool_execution, tool_env).run_one(task)
    assert run.passed, (run.result.stop_reason, run.result.error, run.result.final_answer)
    steps = run.result.steps
    for index in task.failing_steps:
        failed = steps[index]
        assert failed.error is not None, failed
        retry = next(s for s in steps[index + 1 :] if s.name == failed.name)
        assert retry.error is None


async def test_model_failure_ends_in_error(
    harness_name: str, tool_execution: ToolExecution, tool_env: McpToolEnvironment
) -> None:
    run = await runner(harness_name, tool_execution, tool_env, scripts={}).run_one(PROBE)
    assert run.result.stop_reason is StopReason.ERROR
    assert run.result.error is not None
    assert "ScriptExhaustedError" in run.result.error


async def test_exports_c1(
    harness_name: str, tool_execution: ToolExecution, tool_env: McpToolEnvironment
) -> None:
    run = await runner(harness_name, tool_execution, tool_env).run_one(get_task("search-founder"))
    document = export_c1(run.result)  # validates against the C1 model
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


FETCH_DELAY_S = 0.2


async def test_tool_execution_mode_decides_whether_calls_overlap(
    harness_name: str, tool_execution: ToolExecution, tool_env: McpToolEnvironment
) -> None:
    """open-orders-audit asks for three fetches in one turn. Each call takes 200 ms here, so
    calls that overlap are unmistakable; one-at-a-time calls never do."""
    slow_tools = DelayedToolEnvironment(tool_env, FETCH_DELAY_S)
    run = await runner(harness_name, tool_execution, slow_tools).run_one(
        get_task("open-orders-audit")
    )
    assert run.passed, (run.result.stop_reason, run.result.error)
    steps = run.result.steps
    fetches = [s for s in steps if s.name == "fetch"]
    assert [s.arguments["path"] for s in fetches] == [
        "/orders/A100",
        "/orders/A101",
        "/orders/A102",
    ]
    assert [s.started_ms for s in steps] == sorted(s.started_ms for s in steps)
    expected_peak = 3 if tool_execution is ToolExecution.PARALLEL else 1
    assert peak_concurrency(steps) == expected_peak


async def test_long_context_task_shows_who_trims(
    harness_name: str, tool_execution: ToolExecution, tool_env: McpToolEnvironment
) -> None:
    """Only the baseline trims; the SDK harnesses send the whole conversation every turn."""
    run = await runner(harness_name, tool_execution, tool_env).run_one(
        get_task("long-manifest-audit")
    )
    result = run.result
    assert run.passed, (result.stop_reason, result.error)
    if harness_name != "baseline":
        assert result.context_trims == ()
        return
    # Three manifests of about 14,000 characters do not fit a 32,000-character budget, so
    # the requests after the third fetch leave the first manifest out.
    assert [trim.turn for trim in result.context_trims] == [4, 5]
    assert all(trim.exchanges == 1 for trim in result.context_trims)
    assert all(trim.chars > 13_000 for trim in result.context_trims)
    assert all(trim.kept_chars <= DEFAULT_CONTEXT_BUDGET_CHARS for trim in result.context_trims)
