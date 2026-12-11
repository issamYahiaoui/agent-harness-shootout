"""Recorded traffic replays only if every harness sends the same requests on every run.

Tape matches a request on its method, path and canonical JSON body, after the rules in
`tapes/redact.txt` replace text that changes between runs (the Claude Code CLI's temporary
working directory and today's date). These tests run each harness twice over HTTP and compare
the request bodies with the same rules applied, so a harness or SDK upgrade that adds a new
changing field fails here, not only in the replay job.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from shootout.adapters.harnesses.registry import create_harness, harness_names
from shootout.adapters.models.openai_compatible import OpenAICompatibleModelSource
from shootout.adapters.tools.mcp_toolbox import McpToolEnvironment
from shootout.application.run_tasks import RunTasks
from shootout.domain.task import Limits
from shootout.suite.scripts import SCRIPTS
from shootout.suite.tasks import get_task
from tests.openai_fake import ScriptedCompletions, serve

RULES_FILE = Path(__file__).parents[2] / "tapes" / "redact.txt"
TASK_IDS = ("calc-arithmetic", "recover-order-id")
"""One plain task and one whose script includes a failing tool call and a retry."""


def redaction_rules() -> list[re.Pattern[str]]:
    """The patterns of `PATH=REGEX` lines; every rule here applies to `messages.*.content`."""
    rules: list[re.Pattern[str]] = []
    for line in RULES_FILE.read_text().splitlines():
        path, _, pattern = line.partition("=")
        assert path == "messages.*.content", line
        rules.append(re.compile(pattern))
    return rules


def canonical(body: dict[str, Any], rules: list[re.Pattern[str]]) -> str:
    for message in body["messages"]:
        content = message.get("content")
        if isinstance(content, str):
            for rule in rules:
                content = rule.sub("[redacted]", content)
            message["content"] = content
    return json.dumps(body, sort_keys=True)


async def requests_of_one_pass(harness_name: str, tool_env: McpToolEnvironment) -> list[str]:
    rules = redaction_rules()
    with serve(ScriptedCompletions(SCRIPTS)) as fake:
        models = OpenAICompatibleModelSource(fake.base_url, "key", "fake-gpt", max_retries=0)
        use_case = RunTasks(create_harness(harness_name, models), tool_env, Limits())
        runs = await use_case.run_all([get_task(task_id) for task_id in TASK_IDS])
    assert all(run.passed for run in runs)
    return [canonical(request.body, rules) for request in fake.requests]


@pytest.mark.parametrize("harness_name", harness_names())
async def test_two_runs_send_the_same_requests(
    harness_name: str, tool_env: McpToolEnvironment
) -> None:
    first = await requests_of_one_pass(harness_name, tool_env)
    second = await requests_of_one_pass(harness_name, tool_env)
    assert len(first) == sum(len(SCRIPTS[task_id]) for task_id in TASK_IDS)
    assert first == second


def test_rules_hide_only_what_changes() -> None:
    rules = redaction_rules()
    sample = (
        "x-anthropic-billing-header: cc_version=2.1.332.db5; cc_entrypoint=sdk-py;\n"
        " - Primary working directory: /tmp/shootout-claude-1l00zc_w\n"
        " - OS Version: Linux 6.18.44\n"
        "Today's date is 2026-12-11."
    )
    body = {"messages": [{"role": "system", "content": sample}]}
    redacted = json.loads(canonical(body, rules))["messages"][0]["content"]
    for volatile in ("2.1.332.db5", "1l00zc_w", "6.18.44", "2026-12-11"):
        assert volatile not in redacted
    assert "cc_entrypoint=sdk-py" in redacted
    assert "Primary working directory: /tmp/" in redacted
