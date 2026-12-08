"""The Pydantic AI harness: `pydantic_ai.Agent` runs the loop.

The agent talks to the model through a streaming `FunctionModel`, whose stream function
translates Pydantic AI messages into the project's `ChatModel` port and the port's stream back
into Pydantic AI deltas. The run passes an `event_stream_handler`, which is what makes
`Agent.run` request a streamed response. That keeps the scripted fake (and any
real provider behind the port) identical across harnesses, so differences in the results come
from the agent loop, not from the provider client.

Tools are registered with `Tool.from_schema` from the MCP tool specs. Pydantic AI runs the tool
calls of one turn concurrently by default; with `ToolExecution.SEQUENTIAL` each tool is marked
`sequential`, so the calls run one at a time in the order the model asked for them.
"""

import json
import time
from collections.abc import AsyncIterable, AsyncIterator, Callable
from contextlib import aclosing
from typing import Any, cast, override

import pydantic_ai
from pydantic_ai import Agent, RunContext, Tool
from pydantic_ai import messages as pai
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, DeltaToolCalls, FunctionModel

from shootout.adapters.harnesses.baseline import SYSTEM_PROMPT, render_outcome
from shootout.application.ports import AgentHarness, ChatModel, ModelSource, ToolBox
from shootout.application.recorder import Clock, RecordingToolBox, RunRecorder, run_within_limits
from shootout.domain.messages import (
    Message,
    ModelResponse,
    Role,
    StreamEvent,
    TextDelta,
    ToolCall,
    ToolSpec,
)
from shootout.domain.task import Limits, Task, ToolExecution
from shootout.domain.trajectory import JsonValue, RunResult

# The shootout owns its terminal output (the CLI report); Pydantic AI's first-run banner
# would land in the middle of it. This is the documented switch for that.
pydantic_ai.BANNER_ENABLED = False


class PydanticAIHarness(AgentHarness):
    def __init__(
        self,
        models: ModelSource,
        tool_execution: ToolExecution = ToolExecution.SEQUENTIAL,
        clock: Clock = time.monotonic,
    ) -> None:
        self._models = models
        self._sequential = tool_execution is ToolExecution.SEQUENTIAL
        self._clock = clock

    @property
    @override
    def name(self) -> str:
        return "pydantic-ai"

    @override
    async def run(self, task: Task, tools: ToolBox, limits: Limits) -> RunResult:
        model = self._models.for_task(task)
        recorder = RunRecorder(task, self.name, model.name, limits, self._clock)
        recording_tools = RecordingToolBox(tools, recorder)

        async def body() -> str:
            specs = await recording_tools.specs()
            agent = Agent[object, str](
                FunctionModel(
                    stream_function=_stream_function(model, specs, recorder),
                    model_name=model.name,
                ),
                instructions=SYSTEM_PROMPT,
                tools=[_tool(spec, recording_tools, self._sequential) for spec in specs],
                output_type=str,
            )
            result = await agent.run(task.prompt, event_stream_handler=_drain)
            return result.output

        return await run_within_limits(recorder, body)


def _tool(spec: ToolSpec, tools: ToolBox, sequential: bool) -> Tool[object]:
    async def call(**arguments: JsonValue) -> str:
        return render_outcome(await tools.call(spec.name, arguments))

    return Tool[object].from_schema(
        call,
        name=spec.name,
        description=spec.description,
        json_schema=cast(dict[str, Any], spec.parameters),
        sequential=sequential,
    )


type _Delta = str | DeltaToolCalls


def _stream_function(
    model: ChatModel, specs: list[ToolSpec], recorder: RunRecorder
) -> Callable[[list[pai.ModelMessage], AgentInfo], AsyncIterator[_Delta]]:
    async def respond(messages: list[pai.ModelMessage], info: AgentInfo) -> AsyncIterator[_Delta]:
        recorder.begin_turn()
        stream = model.stream(to_domain(messages, info.instructions), specs)
        async with aclosing(stream) as events:
            async for event in events:
                if isinstance(event, ModelResponse):
                    recorder.add_usage(event.usage)
                if (delta := to_delta(event)) is not None:
                    yield delta

    return respond


def to_delta(event: StreamEvent) -> _Delta | None:
    """Text is passed on as it streams. Tool calls are passed on whole, from the final response,
    because only there are their arguments complete and validated. An empty turn still yields
    one empty text delta: a Pydantic AI stream may not be empty."""
    if isinstance(event, TextDelta):
        return event.text
    if not isinstance(event, ModelResponse):
        return None
    if event.tool_calls:
        return {
            index: DeltaToolCall(call.name, json.dumps(call.arguments), tool_call_id=call.id)
            for index, call in enumerate(event.tool_calls)
        }
    return None if event.text else ""


async def _drain(_: RunContext[object], events: AsyncIterable[pai.AgentStreamEvent]) -> None:
    async for _event in events:
        pass


def to_domain(messages: list[pai.ModelMessage], instructions: str | None) -> list[Message]:
    """Pydantic AI history as provider-neutral messages."""
    converted: list[Message] = [Message(Role.SYSTEM, instructions)] if instructions else []
    for message in messages:
        if isinstance(message, pai.ModelResponse):
            converted.append(_response_message(message))
            continue
        for part in message.parts:
            if isinstance(part, pai.SystemPromptPart):
                converted.append(Message(Role.SYSTEM, part.content))
            elif isinstance(part, pai.UserPromptPart):
                content = part.content if isinstance(part.content, str) else str(part.content)
                converted.append(Message(Role.USER, content))
            elif isinstance(part, pai.ToolReturnPart):
                text = part.model_response_str()
                converted.append(Message(Role.TOOL, text, tool_call_id=part.tool_call_id))
            elif isinstance(part, pai.RetryFeedbackPart):
                converted.append(Message(Role.USER, part.model_response()))
    return converted


def _response_message(message: pai.ModelResponse) -> Message:
    text = "".join(part.content for part in message.parts if isinstance(part, pai.TextPart))
    calls = tuple(
        ToolCall(
            id=part.tool_call_id,
            name=part.tool_name,
            arguments=cast(dict[str, JsonValue], part.args_as_dict()),
        )
        for part in message.parts
        if isinstance(part, pai.ToolCallPart)
    )
    return Message(Role.ASSISTANT, text, calls)
