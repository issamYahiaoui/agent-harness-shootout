import pytest

from shootout.adapters.harnesses.registry import create_harness, harness_names
from shootout.adapters.models.scripted import ScriptedModelSource
from shootout.domain.checkers import ContainsChecker
from shootout.domain.errors import UnknownHarnessError, UnknownTaskError
from shootout.domain.task import Task
from shootout.suite.scripts import SCRIPTS
from shootout.suite.tasks import CORE_TASKS, LONG_CONTEXT_TASKS, RECOVERY_TASKS, TASKS, get_task


def test_core_recovery_and_long_context_tasks_with_one_to_six_tool_calls() -> None:
    assert (len(CORE_TASKS), len(RECOVERY_TASKS), len(LONG_CONTEXT_TASKS)) == (10, 3, 1)
    assert len({task.id for task in TASKS}) == 14
    assert all(1 <= len(task.expected_tools) <= 6 for task in TASKS)
    assert {task.checker.kind for task in TASKS} == {"exact", "numeric", "contains"}


@pytest.mark.parametrize("task", TASKS, ids=[t.id for t in TASKS])
def test_every_script_calls_the_expected_tools_and_passes_its_checker(task: Task) -> None:
    script = SCRIPTS[task.id]
    called = [call.name for turn in script for call in turn.calls]
    assert called == list(task.expected_tools)
    final = script[-1].answer
    assert final is not None
    assert task.checker.check(final)


def test_only_recovery_tasks_expect_failing_calls() -> None:
    assert all(task.failing_steps == () for task in CORE_TASKS)
    assert all(task.failing_steps for task in RECOVERY_TASKS)


@pytest.mark.parametrize("task", RECOVERY_TASKS, ids=[t.id for t in RECOVERY_TASKS])
def test_every_failing_call_is_retried_with_the_same_tool(task: Task) -> None:
    for step in task.failing_steps:
        assert task.expected_tools[step] in task.expected_tools[step + 1 :], task.id


def test_failing_steps_must_point_into_expected_tools() -> None:
    with pytest.raises(ValueError, match="failing_steps"):
        Task("t", "p", ContainsChecker(("x",)), ("fetch",), failing_steps=(1,))


def test_lookups_fail_with_typed_errors() -> None:
    with pytest.raises(UnknownTaskError):
        get_task("nope")
    with pytest.raises(UnknownHarnessError, match="baseline"):
        create_harness("nope", ScriptedModelSource(SCRIPTS))
    assert "baseline" in harness_names()
