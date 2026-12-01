"""The local Messages endpoint the Claude Agent SDK adapter points the CLI at."""

import httpx

from shootout.adapters.models.messages_endpoint import (
    MessagesRequest,
    response_body,
    serve_messages_endpoint,
    stream_events,
    to_domain,
)
from shootout.domain.messages import Message, ModelResponse, Role, ToolCall, ToolSpec
from shootout.domain.trajectory import Usage

PREFIX = "mcp__shootout__"


def test_maps_tool_use_and_tool_result_blocks() -> None:
    request = MessagesRequest.model_validate(
        {
            "model": "m",
            "system": [{"type": "text", "text": "Be brief."}],
            "messages": [
                {"role": "user", "content": "What is 1 + 1?"},
                {
                    "role": "assistant",
                    "content": [
                        {"type": "tool_use", "id": "t1", "name": "calculator", "input": {"x": 1}}
                    ],
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": "t1",
                            "content": [{"type": "text", "text": "2"}],
                        },
                    ],
                },
            ],
            "unknown_field": True,
        }
    )
    messages = to_domain(request)
    assert [m.role for m in messages] == [Role.SYSTEM, Role.USER, Role.ASSISTANT, Role.TOOL]
    assert messages[2].tool_calls == (ToolCall("t1", "calculator", {"x": 1}),)
    assert (messages[3].content, messages[3].tool_call_id) == ("2", "t1")


def test_stream_carries_tool_input_as_json_delta() -> None:
    response = ModelResponse("", (ToolCall("t1", "calculator", {"x": 1}),), Usage(5, 2))
    body = response_body(response, "m", PREFIX)
    assert body["content"][0]["name"] == f"{PREFIX}calculator"
    assert body["stop_reason"] == "tool_use"
    names = [name for name, _ in stream_events(body)]
    assert names[0] == "message_start"
    assert names[-1] == "message_stop"
    delta = next(data for name, data in stream_events(body) if name == "content_block_delta")
    assert delta["delta"]["partial_json"] == '{"x": 1}'


def request(text: str, tools: list[dict[str, str]]) -> dict[str, object]:
    return {"model": "m", "messages": [{"role": "user", "content": text}], "tools": tools}


async def test_serves_only_prefixed_tools_and_reports_failures() -> None:
    seen: list[list[ToolSpec]] = []

    async def respond(messages: list[Message], specs: list[ToolSpec]) -> ModelResponse:
        seen.append(specs)
        if messages[-1].content == "fail":
            raise RuntimeError("boom")
        return ModelResponse(text="hi")

    tools = [{"name": f"{PREFIX}calculator"}, {"name": "Bash"}]
    async with serve_messages_endpoint(respond, PREFIX) as url, httpx.AsyncClient() as client:
        ok = await client.post(f"{url}/v1/messages", json=request("hello", tools))
        failed = await client.post(f"{url}/v1/messages", json=request("fail", []))
    assert ok.json()["content"] == [{"type": "text", "text": "hi"}]
    assert [spec.name for spec in seen[0]] == ["calculator"]
    assert failed.status_code == 400
    assert "RuntimeError: boom" in failed.json()["error"]["message"]
