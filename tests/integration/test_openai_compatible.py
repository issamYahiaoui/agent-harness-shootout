"""Integration test for the OpenAI-compatible model adapter, over HTTP against a local fake."""

import json
from pathlib import Path
from typing import Any

import openai
import pytest

from shootout.adapters.models.openai_compatible import OpenAICompatibleModelSource, Pricing
from shootout.domain.errors import ModelOutputError
from shootout.domain.messages import Message, Role, ToolCall, ToolSpec
from shootout.suite.tasks import get_task
from tests.openai_fake import replay, serve

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "openai"
TOOL_CALLS: dict[str, Any] = json.loads((FIXTURES / "tool_calls.json").read_text())
CALCULATOR = ToolSpec(
    "calculator",
    "Evaluate an arithmetic expression.",
    {"type": "object", "properties": {"expression": {"type": "string"}}},
)
HISTORY = (
    Message(Role.SYSTEM, "You are an agent."),
    Message(Role.USER, "What is 1234 * 56?"),
    Message(Role.ASSISTANT, "", (ToolCall("call_1", "calculator", {"expression": "1234 * 56"}),)),
    Message(Role.TOOL, "69104", tool_call_id="call_1"),
)


def _source(base_url: str, pricing: Pricing = Pricing()) -> OpenAICompatibleModelSource:
    return OpenAICompatibleModelSource(
        base_url, "test-key", "gpt-5-mini", pricing=pricing, max_retries=0
    )


async def test_replays_a_tool_call_response() -> None:
    with serve(replay((200, TOOL_CALLS))) as fake:
        model = _source(fake.base_url, Pricing(2.0, 8.0)).for_task(get_task("search-founder"))
        response = await model.complete(HISTORY, [CALCULATOR])

    assert response.text == ""
    assert response.tool_calls == (
        ToolCall("call_kW3nT6o1", "search", {"query": "Kestrel founded", "limit": 1}),
        ToolCall("call_p9QzV2c4", "calculator", {"expression": "1234 * 56"}),
    )
    assert (response.usage.input_tokens, response.usage.output_tokens) == (412, 58)
    assert response.usage.cached_tokens == 256
    assert response.usage.cost_usd == pytest.approx((412 * 2.0 + 58 * 8.0) / 1_000_000)
    assert (model.name, model.provider) == ("gpt-5-mini", "openai")


async def test_sends_the_conversation_and_tools_in_chat_completions_form() -> None:
    with serve(replay((200, TOOL_CALLS))) as fake:
        await (
            _source(fake.base_url)
            .for_task(get_task("search-founder"))
            .complete(HISTORY, [CALCULATOR])
        )

    [request] = fake.requests
    assert request.path == "/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer test-key"
    body = request.body
    assert body["model"] == "gpt-5-mini"
    assert [m["role"] for m in body["messages"]] == ["system", "user", "assistant", "tool"]
    assert body["messages"][2]["tool_calls"] == [
        {
            "id": "call_1",
            "type": "function",
            "function": {"name": "calculator", "arguments": '{"expression": "1234 * 56"}'},
        }
    ]
    assert body["messages"][3] == {"role": "tool", "tool_call_id": "call_1", "content": "69104"}
    assert body["tools"] == [
        {
            "type": "function",
            "function": {
                "name": "calculator",
                "description": "Evaluate an arithmetic expression.",
                "parameters": CALCULATOR.parameters,
            },
        }
    ]


async def test_malformed_tool_arguments_raise_a_typed_error() -> None:
    broken = json.loads(json.dumps(TOOL_CALLS))
    broken["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"] = '{"query": '
    with serve(replay((200, broken))) as fake:
        model = _source(fake.base_url).for_task(get_task("search-founder"))
        with pytest.raises(ModelOutputError, match="arguments for search"):
            await model.complete(HISTORY, [])


async def test_provider_errors_propagate() -> None:
    error = {"error": {"message": "bad key", "type": "invalid_request_error"}}
    with serve(replay((401, error))) as fake:
        model = _source(fake.base_url).for_task(get_task("search-founder"))
        with pytest.raises(openai.AuthenticationError):
            await model.complete(HISTORY, [])
