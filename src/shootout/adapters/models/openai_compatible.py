"""A real model behind the `ChatModel` port: any OpenAI-compatible chat completions endpoint.

Base URL and key are configuration (contract C4), so the same adapter reaches OpenAI, a local
server such as Ollama or vLLM, a gateway, or `llm-replay-proxy`. Every harness drives the port
(ADR 0002), so a run through any of the five harnesses talks to this one adapter.

Tool arguments arrive as a JSON string the model wrote; they are validated with Pydantic and a
malformed one ends the run with `ModelOutputError` instead of reaching a tool. A streamed turn
asks for usage in the last chunk (`stream_options.include_usage`) and is validated the same way
once the stream ends.
"""

import json
from collections.abc import AsyncGenerator, Iterator, Sequence
from dataclasses import dataclass, field
from typing import override

from openai import AsyncOpenAI
from openai.types.chat import (
    ChatCompletion,
    ChatCompletionChunk,
    ChatCompletionFunctionToolParam,
    ChatCompletionMessageParam,
)
from openai.types.completion_usage import CompletionUsage
from pydantic import TypeAdapter, ValidationError

from shootout.application.ports import ChatModel, ModelSource
from shootout.domain.errors import ModelOutputError
from shootout.domain.messages import (
    Message,
    ModelResponse,
    Role,
    StreamEvent,
    TextDelta,
    ToolCall,
    ToolCallDelta,
    ToolSpec,
)
from shootout.domain.task import Task
from shootout.domain.trajectory import JsonValue, Usage

_ARGUMENTS = TypeAdapter(dict[str, JsonValue])
_PER_MILLION = 1_000_000


@dataclass(frozen=True, slots=True)
class Pricing:
    """USD per million tokens. Zero means unknown: runs then report a cost of 0."""

    input_per_mtok: float = 0.0
    output_per_mtok: float = 0.0

    def cost(self, input_tokens: int, output_tokens: int) -> float:
        return (
            input_tokens * self.input_per_mtok + output_tokens * self.output_per_mtok
        ) / _PER_MILLION


class OpenAICompatibleModel(ChatModel):
    def __init__(
        self, client: AsyncOpenAI, model: str, provider: str, pricing: Pricing = Pricing()
    ) -> None:
        self._client = client
        self._model = model
        self._provider = provider
        self._pricing = pricing

    @property
    @override
    def name(self) -> str:
        return self._model

    @property
    @override
    def provider(self) -> str:
        return self._provider

    @override
    async def complete(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> ModelResponse:
        completion = await self._client.chat.completions.create(
            model=self._model,
            messages=[to_openai_message(m) for m in messages],
            tools=[to_openai_tool(t) for t in tools],
        )
        return from_completion(completion, self._pricing)

    @override
    async def stream(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> AsyncGenerator[StreamEvent]:
        chunks = await self._client.chat.completions.create(
            model=self._model,
            messages=[to_openai_message(m) for m in messages],
            tools=[to_openai_tool(t) for t in tools],
            stream=True,
            stream_options={"include_usage": True},
        )
        turn = StreamedTurn()
        async with chunks:
            async for chunk in chunks:
                for event in turn.add(chunk):
                    yield event
        yield turn.response(self._pricing)


class OpenAICompatibleModelSource(ModelSource):
    """One client for every run; the endpoint is stateless, so runs never share anything."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        provider: str = "openai",
        pricing: Pricing = Pricing(),
        max_retries: int = 2,
    ) -> None:
        self._client = AsyncOpenAI(base_url=base_url, api_key=api_key, max_retries=max_retries)
        self._model = model
        self._provider = provider
        self._pricing = pricing

    @property
    @override
    def name(self) -> str:
        return self._model

    @override
    def for_task(self, task: Task) -> OpenAICompatibleModel:
        return OpenAICompatibleModel(self._client, self._model, self._provider, self._pricing)


def to_openai_message(message: Message) -> ChatCompletionMessageParam:
    match message.role:
        case Role.SYSTEM:
            return {"role": "system", "content": message.content}
        case Role.USER:
            return {"role": "user", "content": message.content}
        case Role.TOOL:
            return {
                "role": "tool",
                "tool_call_id": message.tool_call_id or "",
                "content": message.content,
            }
        case Role.ASSISTANT:
            if not message.tool_calls:
                return {"role": "assistant", "content": message.content}
            return {
                "role": "assistant",
                "content": message.content or None,
                "tool_calls": [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {"name": call.name, "arguments": json.dumps(call.arguments)},
                    }
                    for call in message.tool_calls
                ],
            }


def to_openai_tool(spec: ToolSpec) -> ChatCompletionFunctionToolParam:
    return {
        "type": "function",
        "function": {
            "name": spec.name,
            "description": spec.description,
            "parameters": dict[str, object](spec.parameters),
        },
    }


def from_completion(completion: ChatCompletion, pricing: Pricing = Pricing()) -> ModelResponse:
    if not completion.choices:
        raise ModelOutputError("the completion has no choices")
    message = completion.choices[0].message
    calls = tuple(
        ToolCall(
            id=call.id,
            name=call.function.name,
            arguments=_arguments(call.function.name, call.function.arguments),
        )
        for call in message.tool_calls or ()
        if call.type == "function"
    )
    return ModelResponse(
        text=message.content or "", tool_calls=calls, usage=_usage(completion.usage, pricing)
    )


@dataclass
class _PartialCall:
    id: str = ""
    name: str = ""
    arguments: list[str] = field(default_factory=list[str])


@dataclass
class StreamedTurn:
    """Puts a streamed completion back together, chunk by chunk."""

    text: list[str] = field(default_factory=list[str])
    calls: dict[int, _PartialCall] = field(default_factory=dict[int, _PartialCall])
    usage: CompletionUsage | None = None

    def add(self, chunk: ChatCompletionChunk) -> Iterator[TextDelta | ToolCallDelta]:
        """Take one chunk in; yield the deltas in it that carry output.

        Chunks with only a role, an id or usage are not output, so they yield nothing.
        """
        if chunk.usage is not None:
            self.usage = chunk.usage
        for choice in chunk.choices[:1]:
            delta = choice.delta
            if delta.content:
                self.text.append(delta.content)
                yield TextDelta(delta.content)
            for piece in delta.tool_calls or ():
                call = self.calls.setdefault(piece.index, _PartialCall())
                call.id = call.id or piece.id or ""
                name = (piece.function.name if piece.function else None) or ""
                arguments = (piece.function.arguments if piece.function else None) or ""
                call.name += name
                call.arguments.append(arguments)
                if name or arguments:
                    yield ToolCallDelta(piece.index, call.id, name, arguments)

    def response(self, pricing: Pricing = Pricing()) -> ModelResponse:
        calls = tuple(
            ToolCall(
                id=call.id,
                name=call.name,
                arguments=_arguments(call.name, "".join(call.arguments)),
            )
            for _, call in sorted(self.calls.items())
        )
        return ModelResponse(
            text="".join(self.text), tool_calls=calls, usage=_usage(self.usage, pricing)
        )


def _arguments(name: str, arguments: str) -> dict[str, JsonValue]:
    raw = arguments.strip() or "{}"
    try:
        return _ARGUMENTS.validate_json(raw)
    except ValidationError as exc:
        raise ModelOutputError(f"arguments for {name} are not a JSON object: {raw[:200]}") from exc


def _usage(usage: CompletionUsage | None, pricing: Pricing) -> Usage:
    if usage is None:
        return Usage()
    details = usage.prompt_tokens_details
    return Usage(
        input_tokens=usage.prompt_tokens,
        output_tokens=usage.completion_tokens,
        cached_tokens=(details.cached_tokens or 0) if details else 0,
        cost_usd=pricing.cost(usage.prompt_tokens, usage.completion_tokens),
    )
