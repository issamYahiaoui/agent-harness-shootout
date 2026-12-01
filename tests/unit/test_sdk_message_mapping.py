"""Each SDK adapter maps its own message history to provider-neutral messages and back."""

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage
from pydantic_ai import messages as pai

from shootout.adapters.harnesses import langgraph_harness, pydantic_ai_harness
from shootout.domain.messages import ModelResponse, Role, ToolCall
from shootout.domain.trajectory import Usage

RESPONSE = ModelResponse(
    text="",
    tool_calls=(ToolCall("c1", "calculator", {"expression": "1 + 1"}),),
    usage=Usage(input_tokens=10, output_tokens=3, cached_tokens=2),
)


def test_pydantic_ai_round_trip() -> None:
    response = pydantic_ai_harness.from_domain(RESPONSE)
    assert response.usage.input_tokens == 10
    assert response.usage.cache_read_tokens == 2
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
