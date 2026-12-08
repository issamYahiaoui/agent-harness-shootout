"""Each SDK adapter maps its own message history to provider-neutral messages and back."""

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage
from pydantic_ai import messages as pai
from pydantic_ai.models.function import DeltaToolCall

from shootout.adapters.harnesses import langgraph_harness, pydantic_ai_harness
from shootout.domain.messages import ModelResponse, Role, TextDelta, ToolCall, ToolCallDelta
from shootout.domain.trajectory import Usage

RESPONSE = ModelResponse(
    text="",
    tool_calls=(ToolCall("c1", "calculator", {"expression": "1 + 1"}),),
    usage=Usage(input_tokens=10, output_tokens=3, cached_tokens=2),
)


def test_pydantic_ai_stream_deltas() -> None:
    to_delta = pydantic_ai_harness.to_delta
    assert to_delta(TextDelta("The answer")) == "The answer"
    assert to_delta(ToolCallDelta(0, "c1", "calculator", '{"expr')) is None
    assert to_delta(RESPONSE) == {
        0: DeltaToolCall("calculator", '{"expression": "1 + 1"}', tool_call_id="c1")
    }
    assert to_delta(ModelResponse(text="2")) is None  # already sent as text deltas
    assert to_delta(ModelResponse()) == ""


def test_pydantic_ai_round_trip() -> None:
    response = pai.ModelResponse(
        parts=[pai.ToolCallPart("calculator", {"expression": "1 + 1"}, "c1")]
    )
    history: list[pai.ModelMessage] = [
        pai.ModelRequest(parts=[pai.UserPromptPart("What is 1 + 1?")]),
        response,
        pai.ModelRequest(parts=[pai.ToolReturnPart("calculator", "2", tool_call_id="c1")]),
    ]
    messages = pydantic_ai_harness.to_domain(history, "Be brief.")
    assert [m.role for m in messages] == [Role.SYSTEM, Role.USER, Role.ASSISTANT, Role.TOOL]
    assert messages[2].tool_calls == RESPONSE.tool_calls
    assert (messages[3].content, messages[3].tool_call_id) == ("2", "c1")


def test_langgraph_round_trip() -> None:
    response = langgraph_harness.from_domain(RESPONSE)
    assert response.usage_metadata is not None
    assert response.usage_metadata["output_tokens"] == 3
    history: list[AnyMessage] = [
        SystemMessage("Be brief."),
        HumanMessage("What is 1 + 1?"),
        response,
        ToolMessage(content="2", tool_call_id="c1"),
        AIMessage(content="2"),
    ]
    messages = langgraph_harness.to_domain(history)
    roles = [m.role for m in messages]
    assert roles == [Role.SYSTEM, Role.USER, Role.ASSISTANT, Role.TOOL, Role.ASSISTANT]
    assert messages[2].tool_calls == RESPONSE.tool_calls
    assert messages[4].content == "2"


def test_openai_agents_round_trip() -> None:
    from shootout.adapters.harnesses import openai_agents_harness as oa

    response = oa.from_domain(RESPONSE)
    assert response.usage.input_tokens_details.cached_tokens == 2
    items = [item.model_dump(exclude_none=True) for item in response.output]
    history = [
        {"role": "user", "content": "What is 1 + 1?"},
        *items,
        {"type": "function_call_output", "call_id": "c1", "output": "2"},
    ]
    messages = oa.to_domain("Be brief.", history)  # pyright: ignore[reportArgumentType]
    assert [m.role for m in messages] == [Role.SYSTEM, Role.USER, Role.ASSISTANT, Role.TOOL]
    assert messages[2].tool_calls == RESPONSE.tool_calls
