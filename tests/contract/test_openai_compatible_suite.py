"""Every harness solves the whole suite through the real OpenAI-compatible adapter.

The model is the scripted fake again, but served over HTTP in chat completions form, so this
covers the path a real provider takes: harness -> `ChatModel` port -> HTTP -> provider.
"""

import pytest

from shootout.adapters.harnesses.registry import create_harness, harness_names
from shootout.adapters.models.openai_compatible import OpenAICompatibleModelSource
from shootout.adapters.tools.mcp_toolbox import McpToolEnvironment
from shootout.application.run_tasks import RunTasks
from shootout.domain.task import Limits
from shootout.domain.trajectory import StopReason
from shootout.suite.scripts import SCRIPTS
from shootout.suite.tasks import TASKS
from tests.openai_fake import ScriptedCompletions, serve

STREAMING = {"baseline", "pydantic-ai"}
"""Harnesses that read the model through `ChatModel.stream`; the others call `complete`."""


@pytest.mark.parametrize("harness_name", harness_names())
async def test_solves_every_task_over_http(harness_name: str, tool_env: McpToolEnvironment) -> None:
    with serve(ScriptedCompletions(SCRIPTS)) as fake:
        models = OpenAICompatibleModelSource(fake.base_url, "key", "fake-gpt", max_retries=0)
        use_case = RunTasks(create_harness(harness_name, models), tool_env, Limits())
        runs = await use_case.run_all(TASKS)

    assert {bool(request.body.get("stream")) for request in fake.requests} == {
        harness_name in STREAMING
    }
    for task, run in zip(TASKS, runs, strict=True):
        result = run.result
        assert run.passed, (task.id, result.stop_reason, result.error, result.final_answer)
        assert result.stop_reason is StopReason.COMPLETED
        assert [step.name for step in result.steps] == list(task.expected_tools)
        assert result.model == "fake-gpt"
        assert result.usage.input_tokens > 0
    assert len(fake.requests) == sum(len(SCRIPTS[t.id]) for t in TASKS)
