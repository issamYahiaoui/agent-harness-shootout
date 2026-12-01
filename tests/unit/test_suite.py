import pytest

from shootout.adapters.harnesses.registry import create_harness, harness_names
from shootout.adapters.models.scripted import ScriptedModelSource
from shootout.domain.errors import UnknownHarnessError, UnknownTaskError
from shootout.domain.task import Task
from shootout.suite.scripts import SCRIPTS
from shootout.suite.tasks import TASKS, get_task


def test_ten_tasks_with_one_to_six_tool_calls() -> None:
    assert len(TASKS) == 10
    assert len({task.id for task in TASKS}) == 10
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


def test_lookups_fail_with_typed_errors() -> None:
    with pytest.raises(UnknownTaskError):
        get_task("nope")
    with pytest.raises(UnknownHarnessError, match="baseline"):
        create_harness("nope", ScriptedModelSource(SCRIPTS))
    assert "baseline" in harness_names()
