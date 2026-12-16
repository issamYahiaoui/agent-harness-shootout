"""The Claude Agent SDK harness: the Claude Code CLI (bundled with the SDK) runs the loop.

The CLI talks to the Anthropic Messages API, so the adapter serves a local Messages endpoint
backed by the `ChatModel` port and points the CLI at it with `ANTHROPIC_BASE_URL` (contract
C4, ADR 0002). Tools are in-process SDK MCP tools built from the MCP tool specs; the CLI's
built-in tools (Bash, Read, Edit, ...) are switched off. Each run gets its own empty config
and working directory, and the host's Claude Code and Anthropic variables are cleared from the
CLI's environment, so nothing from the host's setup (an account, an email, a session) reaches
the prompt the model is sent.

The CLI runs the calls of one turn concurrently when the tools are marked read-only, which the
adapter passes on from the MCP `readOnlyHint`. With `ToolExecution.SEQUENTIAL` a
`TurnSequencer` keyed on tool name and arguments runs them one at a time in the model's order;
with `PARALLEL` they run as the CLI sends them.
"""

import json
import os
import tempfile
import time
from collections.abc import Mapping
from typing import Any, cast, override

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    SdkMcpTool,
    TextBlock,
    ToolAnnotations,
    create_sdk_mcp_server,
    query,
)

from shootout.adapters.harnesses.baseline import SYSTEM_PROMPT, render_outcome
from shootout.adapters.models.messages_endpoint import serve_messages_endpoint
from shootout.application.ports import AgentHarness, ChatModel, ModelSource, ToolBox
from shootout.application.recorder import Clock, RecordingToolBox, RunRecorder, run_within_limits
from shootout.application.sequencer import TurnSequencer
from shootout.domain.messages import Message, ModelResponse, ToolSpec
from shootout.domain.task import Limits, Task, ToolExecution
from shootout.domain.trajectory import JsonValue, RunResult

SERVER_NAME = "shootout"
TOOL_PREFIX = f"mcp__{SERVER_NAME}__"
HOST_PREFIXES = ("CLAUDE", "CCR_", "ANTHROPIC_")
"""Variables the CLI reads as its own setup. The SDK passes the host environment on, so a run
started from inside a Claude Code session would otherwise inherit that session's context."""


class ClaudeAgentHarness(AgentHarness):
    def __init__(
        self,
        models: ModelSource,
        tool_execution: ToolExecution = ToolExecution.SEQUENTIAL,
        clock: Clock = time.monotonic,
    ) -> None:
        self._models = models
        self._tool_execution = tool_execution
        self._clock = clock

    @property
    @override
    def name(self) -> str:
        return "claude-agent"

    @override
    async def run(self, task: Task, tools: ToolBox, limits: Limits) -> RunResult:
        model = self._models.for_task(task)
        recorder = RunRecorder(task, self.name, model.name, limits, self._clock)
        recording_tools = RecordingToolBox(tools, recorder)
        return await run_within_limits(
            recorder, lambda: self._run(task, model, recording_tools, recorder)
        )

    async def _run(
        self, task: Task, model: ChatModel, tools: ToolBox, recorder: RunRecorder
    ) -> str:
        specs = await tools.specs()
        sequencer = TurnSequencer(self._tool_execution)
        bridge = _Bridge(model, recorder, sequencer)
        async with serve_messages_endpoint(bridge.respond, TOOL_PREFIX) as base_url:
            # The CLI can still be writing to its config dir as it exits; a leftover file
            # must not turn a finished run into an error.
            with tempfile.TemporaryDirectory(
                prefix="shootout-claude-", ignore_cleanup_errors=True
            ) as home:
                options = ClaudeAgentOptions(
                    tools=[],
                    mcp_servers={
                        SERVER_NAME: create_sdk_mcp_server(
                            SERVER_NAME, tools=[_tool(spec, tools, sequencer) for spec in specs]
                        )
                    },
                    allowed_tools=[TOOL_PREFIX + spec.name for spec in specs],
                    system_prompt=SYSTEM_PROMPT,
                    # The recorder's turn limit always trips before the CLI's own.
                    max_turns=recorder.limits.max_turns + 1,
                    model=model.name,
                    setting_sources=[],
                    cwd=home,
                    env=cli_environment(os.environ, base_url, home),
                    stderr=lambda _line: None,
                )
                try:
                    answer = await _final_answer(query(prompt=task.prompt, options=options))
                except Exception as exc:
                    # The CLI reports a failed request as its own error; raise the cause.
                    raise (bridge.failure or exc) from exc
        if bridge.failure is not None:
            raise bridge.failure
        return answer


def cli_environment(host: Mapping[str, str], base_url: str, home: str) -> dict[str, str]:
    """The CLI's variables: the host's own Claude Code setup cleared, then the local endpoint."""
    cleared = {name: "" for name in host if name.upper().startswith(HOST_PREFIXES)}
    return cleared | {
        "ANTHROPIC_BASE_URL": base_url,
        "ANTHROPIC_API_KEY": "shootout-local-endpoint",
        "CLAUDE_CONFIG_DIR": home,
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        # The SDK's own value. Cleared, the CLI names itself instead, and the requests a run
        # sends would depend on whether it was started from inside Claude Code.
        "CLAUDE_CODE_ENTRYPOINT": "sdk-py",
    }


async def _final_answer(messages: Any) -> str:
    """The result text, or the last assistant text if the CLI ended without one."""
    last_text = ""
    async for message in messages:
        if isinstance(message, AssistantMessage):
            texts = [b.text for b in message.content if isinstance(b, TextBlock)]
            last_text = "".join(texts) or last_text
        elif isinstance(message, ResultMessage) and not message.is_error and message.result:
            return message.result
    return last_text


class _Bridge:
    """Serves the endpoint's requests from the port and keeps the first failure for the run."""

    def __init__(self, model: ChatModel, recorder: RunRecorder, sequencer: TurnSequencer) -> None:
        self._model = model
        self._recorder = recorder
        self._sequencer = sequencer
        self.failure: Exception | None = None

    async def respond(self, messages: list[Message], specs: list[ToolSpec]) -> ModelResponse:
        try:
            self._recorder.begin_turn()
            response = await self._model.complete(messages, specs)
        except Exception as exc:
            self.failure = self.failure or exc
            raise
        self._recorder.add_usage(response.usage)
        self._sequencer.expect([_key(c.name, c.arguments) for c in response.tool_calls])
        return response


def _key(name: str, arguments: dict[str, JsonValue]) -> str:
    return f"{name}:{json.dumps(arguments, sort_keys=True)}"


def _tool(spec: ToolSpec, tools: ToolBox, sequencer: TurnSequencer) -> SdkMcpTool[Any]:
    async def handler(arguments: dict[str, JsonValue]) -> dict[str, Any]:
        async with sequencer.turn_of(_key(spec.name, arguments)):
            text = render_outcome(await tools.call(spec.name, arguments))
        return {"content": [{"type": "text", "text": text}]}

    schema = cast(dict[str, Any], spec.parameters)
    annotations = ToolAnnotations(read_only_hint=spec.read_only)
    return SdkMcpTool(spec.name, spec.description, schema, handler, annotations)
