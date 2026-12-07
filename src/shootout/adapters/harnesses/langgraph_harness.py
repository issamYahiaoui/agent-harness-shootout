"""The LangGraph harness: a two-node `StateGraph` (agent, tools) runs the loop.

The agent node translates LangChain messages into the project's `ChatModel` port and back,
so every harness drives the same model. Tools are LangChain `StructuredTool`s built from the
MCP tool specs. With `ToolExecution.PARALLEL` the tools node is LangGraph's prebuilt `ToolNode`,
which runs the calls of one turn concurrently. With `SEQUENTIAL` it is a small node that runs
them one at a time in the order the model asked for them, so trajectories never depend on timing.
"""

import time
from typing import Any, cast, override

from langchain_core.messages import (
    AIMessage,
    AnyMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.messages.ai import UsageMetadata
from langchain_core.tools import StructuredTool
from langgraph.graph import (  # pyright: ignore[reportMissingTypeStubs]
    END,
    START,
    MessagesState,
    StateGraph,
)
from langgraph.prebuilt import ToolNode  # pyright: ignore[reportMissingTypeStubs]

from shootout.adapters.harnesses.baseline import SYSTEM_PROMPT, render_outcome
from shootout.application.ports import AgentHarness, ChatModel, ModelSource, ToolBox
from shootout.application.recorder import Clock, RecordingToolBox, RunRecorder, run_within_limits
from shootout.domain.messages import Message, ModelResponse, Role, ToolCall, ToolSpec
from shootout.domain.task import Limits, Task, ToolExecution
from shootout.domain.trajectory import JsonValue, RunResult


class LangGraphHarness(AgentHarness):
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
        return "langgraph"

    @override
    async def run(self, task: Task, tools: ToolBox, limits: Limits) -> RunResult:
        model = self._models.for_task(task)
        recorder = RunRecorder(task, self.name, model.name, limits, self._clock)
        recording_tools = RecordingToolBox(tools, recorder)

        async def body() -> str:
            specs = await recording_tools.specs()
            graph = build_graph(model, specs, recording_tools, recorder, self._tool_execution)
            # Two graph steps per model turn; the recorder's turn limit always trips first.
            config = {"recursion_limit": 2 * limits.max_turns + 5}
            state = await graph.ainvoke(
                {"messages": [SystemMessage(SYSTEM_PROMPT), HumanMessage(task.prompt)]},
                config=config,  # pyright: ignore[reportArgumentType]
            )
            final = cast(list[AnyMessage], state["messages"])[-1]
            return final.text

        return await run_within_limits(recorder, body)


def build_graph(
    model: ChatModel,
    specs: list[ToolSpec],
    tools: ToolBox,
    recorder: RunRecorder,
    tool_execution: ToolExecution = ToolExecution.SEQUENTIAL,
) -> Any:  # the compiled graph's generic type is not useful here
    by_name = {spec.name: _tool(spec, tools) for spec in specs}

    async def agent(state: MessagesState) -> dict[str, list[AnyMessage]]:
        recorder.begin_turn()
        response = await model.complete(to_domain(state["messages"]), specs)
        recorder.add_usage(response.usage)
        return {"messages": [from_domain(response)]}

    async def run_tools(state: MessagesState) -> dict[str, list[AnyMessage]]:
        last = cast(AIMessage, state["messages"][-1])
        results: list[AnyMessage] = []
        for call in last.tool_calls:
            content = await by_name[call["name"]].ainvoke(call["args"])
            results.append(ToolMessage(content=content, tool_call_id=call["id"] or ""))
        return {"messages": results}

    def next_node(state: MessagesState) -> str:
        last = state["messages"][-1]
        return "tools" if isinstance(last, AIMessage) and last.tool_calls else END

    graph = StateGraph(MessagesState)
    graph.add_node("agent", agent)  # pyright: ignore[reportUnknownMemberType]
    if tool_execution is ToolExecution.PARALLEL:
        graph.add_node("tools", ToolNode(list(by_name.values())))  # pyright: ignore[reportUnknownMemberType]
    else:
        graph.add_node("tools", run_tools)  # pyright: ignore[reportUnknownMemberType]
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", next_node, ["tools", END])
    graph.add_edge("tools", "agent")
    return graph.compile()  # pyright: ignore[reportUnknownMemberType]


def _tool(spec: ToolSpec, tools: ToolBox) -> StructuredTool:
    async def call(**arguments: JsonValue) -> str:
        return render_outcome(await tools.call(spec.name, arguments))

    return StructuredTool.from_function(
        coroutine=call,
        name=spec.name,
        description=spec.description,
        args_schema=cast(dict[str, Any], spec.parameters),
    )


def to_domain(messages: list[AnyMessage]) -> list[Message]:
    converted: list[Message] = []
    for message in messages:
        if isinstance(message, SystemMessage):
            converted.append(Message(Role.SYSTEM, message.text))
        elif isinstance(message, HumanMessage):
            converted.append(Message(Role.USER, message.text))
        elif isinstance(message, ToolMessage):
            converted.append(Message(Role.TOOL, message.text, tool_call_id=message.tool_call_id))
        elif isinstance(message, AIMessage):
            calls = tuple(
                ToolCall(call["id"] or "", call["name"], cast(dict[str, JsonValue], call["args"]))
                for call in message.tool_calls
            )
            converted.append(Message(Role.ASSISTANT, message.text, calls))
    return converted


def from_domain(response: ModelResponse) -> AIMessage:
    usage = response.usage
    return AIMessage(
        content=response.text,
        tool_calls=[
            {"name": call.name, "args": dict(call.arguments), "id": call.id, "type": "tool_call"}
            for call in response.tool_calls
        ],
        usage_metadata=UsageMetadata(
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            total_tokens=usage.input_tokens + usage.output_tokens,
            input_token_details={"cache_read": usage.cached_tokens},
        ),
    )
