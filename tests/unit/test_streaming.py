"""The scripted fake streams a turn as deltas and ends with the whole response."""

from collections.abc import AsyncGenerator

import pytest

from shootout.adapters.models.scripted import ScriptedModel
from shootout.application.streaming import final_response
from shootout.domain.errors import ModelOutputError
from shootout.domain.messages import (
    Message,
    ModelResponse,
    Role,
    StreamEvent,
    TextDelta,
    ToolCallDelta,
)
from shootout.domain.script import answer, calls

PROMPT = (Message(Role.USER, "What is 2 + 2?"),)


async def collect(stream: AsyncGenerator[StreamEvent]) -> list[StreamEvent]:
    return [event async for event in stream]


async def test_streams_tool_calls_then_the_response() -> None:
    model = ScriptedModel("t", [calls(("calculator", {"expression": "2 + 2"}))])
    *deltas, last = await collect(model.stream(PROMPT, []))

    assert deltas == [ToolCallDelta(0, "call_1_0", "calculator", '{"expression": "2 + 2"}')]
    assert isinstance(last, ModelResponse)
    assert last.tool_calls[0].arguments == {"expression": "2 + 2"}
    assert last.usage.output_tokens > 0


async def test_streams_the_answer_word_by_word() -> None:
    model = ScriptedModel("t", [answer("The total is  4. ")])
    *deltas, last = await collect(model.stream(PROMPT, []))

    assert deltas == [TextDelta("The"), TextDelta(" total"), TextDelta(" is"), TextDelta("  4."),
                      TextDelta(" ")]  # fmt: skip
    assert isinstance(last, ModelResponse)
    assert "".join(d.text for d in deltas if isinstance(d, TextDelta)) == last.text


async def test_complete_and_stream_give_the_same_turn() -> None:
    script = [answer("4")]
    streamed = await final_response(ScriptedModel("t", script).stream(PROMPT, []))
    completed = await ScriptedModel("t", script).complete(PROMPT, [])
    assert streamed == completed


async def test_a_stream_without_a_response_is_a_model_error() -> None:
    async def broken() -> AsyncGenerator[StreamEvent]:
        yield TextDelta("half an answer")

    with pytest.raises(ModelOutputError, match="without a response"):
        await final_response(broken())
