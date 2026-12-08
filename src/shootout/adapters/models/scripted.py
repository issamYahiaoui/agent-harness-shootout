"""A deterministic fake model that plays back a script per task. No network, no keys."""

import asyncio
import json
import re
from collections.abc import AsyncGenerator, Iterable, Mapping, Sequence
from typing import override

from shootout.application.ports import ChatModel, ModelSource
from shootout.application.streaming import final_response
from shootout.domain.errors import ScriptExhaustedError
from shootout.domain.messages import (
    Message,
    ModelResponse,
    StreamEvent,
    TextDelta,
    ToolCall,
    ToolCallDelta,
    ToolSpec,
)
from shootout.domain.script import ScriptedTurn
from shootout.domain.task import Task
from shootout.domain.trajectory import Usage

FAKE_MODEL_NAME = "scripted-fake"
FAKE_PROVIDER = "shootout.scripted"
_CHARS_PER_TOKEN = 4


class ScriptedModel(ChatModel):
    """Returns the next scripted turn on every call, after an optional fixed delay.

    Streamed, the turn arrives as one text delta per word and one delta per tool call, all at
    once after the delay, so the time to the first chunk is the delay.
    Token counts are estimated as characters / 4 so that usage is stable across runs.
    """

    def __init__(
        self,
        task_id: str,
        script: Sequence[ScriptedTurn],
        delay_s: float = 0.0,
        stall_at_turn: int | None = None,
    ) -> None:
        self._task_id = task_id
        self._script = tuple(script)
        self._delay_s = delay_s
        self._stall_at_turn = stall_at_turn
        self._position = 0
        self.received: list[tuple[Message, ...]] = []
        """The messages of every request, so tests can inspect what the harness sent."""

    @property
    @override
    def name(self) -> str:
        return FAKE_MODEL_NAME

    @property
    @override
    def provider(self) -> str:
        return FAKE_PROVIDER

    @override
    async def complete(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> ModelResponse:
        return await final_response(self.stream(messages, tools))

    @override
    async def stream(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> AsyncGenerator[StreamEvent]:
        response = await self._next_turn(messages)
        for word in _words(response.text):
            yield TextDelta(word)
        for index, call in enumerate(response.tool_calls):
            yield ToolCallDelta(index, call.id, call.name, json.dumps(call.arguments))
        yield response

    async def _next_turn(self, messages: Sequence[Message]) -> ModelResponse:
        self.received.append(tuple(messages))
        if self._delay_s:
            await asyncio.sleep(self._delay_s)
        if self._stall_at_turn is not None and self._position + 1 >= self._stall_at_turn:
            await asyncio.Event().wait()  # never answers: only a timeout ends the run
        if self._position >= len(self._script):
            raise ScriptExhaustedError(self._task_id, len(self._script))
        turn = self._script[self._position]
        self._position += 1
        calls = tuple(
            ToolCall(id=f"call_{self._position}_{index}", name=call.name, arguments=call.arguments)
            for index, call in enumerate(turn.calls)
        )
        text = turn.answer or ""
        output = text + "".join(f"{c.name}{c.arguments}" for c in calls)
        usage = Usage(
            input_tokens=_estimate_tokens(m.content for m in messages),
            output_tokens=_estimate_tokens([output]),
        )
        return ModelResponse(text=text, tool_calls=calls, usage=usage)


class ScriptedModelSource(ModelSource):
    """`delay_s` is added to every turn; from turn `stall_at_turn` (1-based) on, the model hangs."""

    def __init__(
        self,
        scripts: Mapping[str, Sequence[ScriptedTurn]],
        delay_s: float = 0.0,
        stall_at_turn: int | None = None,
    ) -> None:
        self._scripts = scripts
        self._delay_s = delay_s
        self._stall_at_turn = stall_at_turn

    @property
    @override
    def name(self) -> str:
        return FAKE_MODEL_NAME

    @override
    def for_task(self, task: Task) -> ScriptedModel:
        script = self._scripts.get(task.id, ())
        return ScriptedModel(task.id, script, self._delay_s, self._stall_at_turn)


def _estimate_tokens(texts: Iterable[str]) -> int:
    total = sum(len(text) for text in texts)
    return max(1, total // _CHARS_PER_TOKEN) if total else 0


def _words(text: str) -> list[str]:
    """Each word with the whitespace before it, so the pieces join back to `text`."""
    return re.findall(r"\s*\S+|\s+$", text)
