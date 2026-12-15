"""The baseline harness: a hand-written agent loop with no framework underneath.

This file is the reference the SDK adapters are measured against, so it stays small and
readable. The whole loop is:

1. Send the system prompt, the task and the tool list to the model. The reply is streamed
   (`ChatModel.stream`); the loop only needs the finished turn, so it reads the stream to the end.
2. If the model answers in text, that is the final answer. Stop.
3. Otherwise run each requested tool, append the results, and go back to 1.
   Tools run one at a time in the model's order, or all at once with `ToolExecution.PARALLEL`;
   either way the results go back in the model's order.

Around that loop sit three guards:

- a step limit: at most `limits.max_turns` model requests (enforced by `RunRecorder`);
- a timeout on the whole run (enforced by `run_within_limits`);
- context trimming: when the conversation grows past a character budget, the oldest
  tool exchanges are dropped, whole, so no tool result loses the call it answers. The run
  records every trim (`RunResult.context_trims`).
"""

import asyncio
import json
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import override

from shootout.application.ports import AgentHarness, ChatModel, ModelSource, ToolBox, ToolOutcome
from shootout.application.recorder import Clock, RecordingToolBox, RunRecorder, run_within_limits
from shootout.application.streaming import final_response
from shootout.domain.messages import Message, Role, ToolCall, ToolSpec
from shootout.domain.task import Limits, Task, ToolExecution
from shootout.domain.trajectory import RunResult

SYSTEM_PROMPT = (
    "You are a careful assistant for Kestrel Logistics. Use the tools to look things up "
    "and to compute; do not guess numbers. When you have the answer, reply with it in "
    "one short sentence."
)
DEFAULT_CONTEXT_BUDGET_CHARS = 32_000
"""Roughly 8k tokens at four characters per token. Small on purpose: trimming should be visible."""


class BaselineHarness(AgentHarness):
    def __init__(
        self,
        models: ModelSource,
        tool_execution: ToolExecution = ToolExecution.SEQUENTIAL,
        context_budget_chars: int = DEFAULT_CONTEXT_BUDGET_CHARS,
        clock: Clock = time.monotonic,
    ) -> None:
        self._models = models
        self._tool_execution = tool_execution
        self._context_budget_chars = context_budget_chars
        self._clock = clock

    @property
    @override
    def name(self) -> str:
        return "baseline"

    @override
    async def run(self, task: Task, tools: ToolBox, limits: Limits) -> RunResult:
        model = self._models.for_task(task)
        recorder = RunRecorder(task, self.name, model.name, limits, self._clock)
        recording_tools = RecordingToolBox(tools, recorder)
        return await run_within_limits(
            recorder, lambda: self._loop(task, model, recording_tools, recorder)
        )

    async def _loop(
        self, task: Task, model: ChatModel, tools: ToolBox, recorder: RunRecorder
    ) -> str:
        specs: list[ToolSpec] = await tools.specs()
        messages: list[Message] = [
            Message(Role.SYSTEM, SYSTEM_PROMPT),
            Message(Role.USER, task.prompt),
        ]
        while True:
            recorder.begin_turn()
            context = trim_context(messages, self._context_budget_chars)
            recorder.record_trim(context.exchanges_dropped, context.chars_dropped, context.chars)
            response = await final_response(model.stream(context.messages, specs))
            recorder.add_usage(response.usage)
            messages.append(Message(Role.ASSISTANT, response.text, response.tool_calls))
            if response.is_final:
                return response.text
            outcomes = await self._run_tools(tools, response.tool_calls)
            for call, outcome in zip(response.tool_calls, outcomes, strict=True):
                messages.append(Message(Role.TOOL, render_outcome(outcome), tool_call_id=call.id))

    async def _run_tools(self, tools: ToolBox, calls: Sequence[ToolCall]) -> list[ToolOutcome]:
        if self._tool_execution is ToolExecution.PARALLEL:
            return list(await asyncio.gather(*(tools.call(c.name, c.arguments) for c in calls)))
        return [await tools.call(c.name, c.arguments) for c in calls]


def render_outcome(outcome: ToolOutcome) -> str:
    """What the model reads back: the JSON result, or the error prefixed with ERROR."""
    if outcome.error is not None:
        return f"ERROR: {outcome.error}"
    if isinstance(outcome.result, str):
        return outcome.result
    return json.dumps(outcome.result, ensure_ascii=False)


@dataclass(frozen=True, slots=True)
class TrimmedContext:
    """What one request sends, and what was left out to fit the budget."""

    messages: list[Message]
    exchanges_dropped: int
    chars_dropped: int
    chars: int


def trim_context(messages: Sequence[Message], budget_chars: int) -> TrimmedContext:
    """Drop the oldest tool exchanges until the conversation fits the budget.

    The first two messages (system prompt and task) are always kept, and so is the most
    recent exchange. An exchange is one assistant message plus the tool results that
    answer it; it is dropped as a unit so no tool result is left without its call.
    A short note tells the model how many exchanges were removed.
    """
    head, exchanges = list(messages[:2]), _group_exchanges(messages[2:])
    dropped: list[list[Message]] = []
    while len(exchanges) > 1 and _size([*head, *_flat(exchanges)]) > budget_chars:
        dropped.append(exchanges.pop(0))
    if dropped:
        head.append(Message(Role.USER, f"[{len(dropped)} earlier tool exchange(s) trimmed]"))
    kept = [*head, *_flat(exchanges)]
    return TrimmedContext(kept, len(dropped), _size(_flat(dropped)), _size(kept))


def _group_exchanges(messages: Sequence[Message]) -> list[list[Message]]:
    exchanges: list[list[Message]] = []
    for message in messages:
        if message.role is Role.TOOL and exchanges:
            exchanges[-1].append(message)
        else:
            exchanges.append([message])
    return exchanges


def _flat(exchanges: Sequence[Sequence[Message]]) -> list[Message]:
    return [message for exchange in exchanges for message in exchange]


def _size(messages: Sequence[Message]) -> int:
    """Characters of text and tool call arguments: what the budget counts."""
    return sum(
        len(m.content) + sum(len(c.name) + len(json.dumps(c.arguments)) for c in m.tool_calls)
        for m in messages
    )
