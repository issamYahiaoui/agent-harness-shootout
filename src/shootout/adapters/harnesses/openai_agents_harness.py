"""The OpenAI Agents SDK harness: `agents.Runner` runs the loop.

The agent's model is a `Model` implementation that translates the SDK's Responses-format
input items into the project's `ChatModel` port and back (ADR 0002). Tools are `FunctionTool`s
built from the MCP tool specs. The SDK starts all tool calls of a turn concurrently. With
`ToolExecution.SEQUENTIAL` each call waits its turn through a `TurnSequencer`, so the calls run
one at a time in the model's order; with `PARALLEL` they run as the SDK starts them.

Tracing to the OpenAI platform is disabled; telemetry goes through OpenTelemetry.
"""

import json
import time
from collections.abc import AsyncIterator, Mapping
from typing import Any, cast, override

from agents import (
    Agent,
    AgentOutputSchemaBase,
    FunctionTool,
    Handoff,
    Model,
    ModelResponse,
    ModelSettings,
    ModelTracing,
    RunConfig,
    Runner,
    RunResult,
    Tool,
    TResponseInputItem,
    Usage,
)
from agents.tool_context import ToolContext
from openai.types.responses import (
    ResponseFunctionToolCall,
    ResponseOutputMessage,
    ResponseOutputText,
    ResponseStreamEvent,
)
from openai.types.responses.response_prompt_param import ResponsePromptParam
from openai.types.responses.response_usage import InputTokensDetails, OutputTokensDetails

from shootout.adapters.harnesses.baseline import SYSTEM_PROMPT, render_outcome
from shootout.application.ports import AgentHarness, ChatModel, ModelSource, ToolBox
from shootout.application.recorder import Clock, RecordingToolBox, RunRecorder, run_within_limits
from shootout.application.sequencer import TurnSequencer
from shootout.domain import messages as domain
from shootout.domain.messages import Message, Role, ToolCall, ToolSpec
from shootout.domain.task import Limits, Task, ToolExecution
from shootout.domain.trajectory import JsonValue
from shootout.domain.trajectory import RunResult as ShootoutRunResult


class OpenAIAgentsHarness(AgentHarness):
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
        return "openai-agents"

    @override
    async def run(self, task: Task, tools: ToolBox, limits: Limits) -> ShootoutRunResult:
        model = self._models.for_task(task)
        recorder = RunRecorder(task, self.name, model.name, limits, self._clock)
        recording_tools = RecordingToolBox(tools, recorder)

        async def body() -> str:
            specs = await recording_tools.specs()
            sequencer = TurnSequencer(self._tool_execution)
            agent = Agent[None](
                name="shootout",
                instructions=SYSTEM_PROMPT,
                model=PortModel(model, specs, recorder, sequencer),
                tools=[_tool(spec, recording_tools, sequencer) for spec in specs],
            )
            # The recorder's turn limit always trips before the SDK's own `max_turns`.
            result: RunResult = await Runner.run(
                agent,
                task.prompt,
                max_turns=limits.max_turns + 1,
                run_config=RunConfig(tracing_disabled=True),
            )
            return str(result.final_output)

        return await run_within_limits(recorder, body)


def _tool(spec: ToolSpec, tools: ToolBox, sequencer: TurnSequencer) -> FunctionTool:
    async def invoke(context: ToolContext[Any], arguments: str) -> str:
        parsed = cast(dict[str, JsonValue], json.loads(arguments or "{}"))
        async with sequencer.turn_of(context.tool_call_id):
            return render_outcome(await tools.call(spec.name, parsed))

    return FunctionTool(
        name=spec.name,
        description=spec.description,
        params_json_schema=cast(dict[str, Any], spec.parameters),
        on_invoke_tool=invoke,
        strict_json_schema=False,
    )


class PortModel(Model):
    """An Agents SDK `Model` that answers through the project's `ChatModel` port."""

    def __init__(
        self,
        model: ChatModel,
        specs: list[ToolSpec],
        recorder: RunRecorder,
        sequencer: TurnSequencer,
    ) -> None:
        self._model = model
        self._specs = specs
        self._recorder = recorder
        self._sequencer = sequencer

    @override
    async def get_response(
        self,
        system_instructions: str | None,
        input: str | list[TResponseInputItem],
        model_settings: ModelSettings,
        tools: list[Tool],
        output_schema: AgentOutputSchemaBase | None,
        handoffs: list[Handoff],
        tracing: ModelTracing,
        *,
        previous_response_id: str | None,
        conversation_id: str | None,
        prompt: ResponsePromptParam | None,
    ) -> ModelResponse:
        self._recorder.begin_turn()
        response = await self._model.complete(to_domain(system_instructions, input), self._specs)
        self._recorder.add_usage(response.usage)
        self._sequencer.expect([call.id for call in response.tool_calls])
        return from_domain(response)

    @override
    def stream_response(
        self,
        system_instructions: str | None,
        input: str | list[TResponseInputItem],
        model_settings: ModelSettings,
        tools: list[Tool],
        output_schema: AgentOutputSchemaBase | None,
        handoffs: list[Handoff],
        tracing: ModelTracing,
        *,
        previous_response_id: str | None,
        conversation_id: str | None,
        prompt: ResponsePromptParam | None,
    ) -> AsyncIterator[ResponseStreamEvent]:
        raise NotImplementedError("the shootout runs the Agents SDK without streaming")


def to_domain(instructions: str | None, items: str | list[TResponseInputItem]) -> list[Message]:
    """Responses-format input items as provider-neutral messages."""
    converted: list[Message] = [Message(Role.SYSTEM, instructions)] if instructions else []
    if isinstance(items, str):
        return [*converted, Message(Role.USER, items)]
    for raw in items:
        item = cast(Mapping[str, Any], raw)
        kind = item.get("type", "message")
        if kind == "function_call":
            arguments = cast(dict[str, JsonValue], json.loads(item.get("arguments") or "{}"))
            call = ToolCall(item["call_id"], item["name"], arguments)
            _append_call(converted, call)
        elif kind == "function_call_output":
            output = item.get("output")
            text = output if isinstance(output, str) else json.dumps(output)
            converted.append(Message(Role.TOOL, text, tool_call_id=item["call_id"]))
        elif kind == "message":
            role = Role(item.get("role", "user"))
            converted.append(Message(role, _text(item.get("content"))))
    return converted


def _append_call(messages: list[Message], call: ToolCall) -> None:
    """Calls of one turn arrive as separate items; group them on one assistant message."""
    last = messages[-1] if messages else None
    if last is not None and last.role is Role.ASSISTANT:
        messages[-1] = Message(Role.ASSISTANT, last.content, (*last.tool_calls, call))
    else:
        messages.append(Message(Role.ASSISTANT, "", (call,)))


def _text(content: Any) -> str:
    if isinstance(content, str):
        return content
    parts = cast(list[Mapping[str, Any]], content or [])
    return "".join(str(part.get("text", "")) for part in parts)


def from_domain(response: domain.ModelResponse) -> ModelResponse:
    output: list[Any] = []
    if response.text:
        output.append(
            ResponseOutputMessage(
                id="msg_0",
                type="message",
                role="assistant",
                status="completed",
                content=[
                    ResponseOutputText(type="output_text", text=response.text, annotations=[])
                ],
            )
        )
    output.extend(
        ResponseFunctionToolCall(
            type="function_call",
            call_id=call.id,
            name=call.name,
            arguments=json.dumps(call.arguments),
        )
        for call in response.tool_calls
    )
    usage = response.usage
    return ModelResponse(
        output=output,
        usage=Usage(
            requests=1,
            input_tokens=usage.input_tokens,
            input_tokens_details=InputTokensDetails(
                cached_tokens=usage.cached_tokens, cache_write_tokens=0
            ),
            output_tokens=usage.output_tokens,
            output_tokens_details=OutputTokensDetails(reasoning_tokens=0),
            total_tokens=usage.input_tokens + usage.output_tokens,
        ),
        response_id=None,
    )
