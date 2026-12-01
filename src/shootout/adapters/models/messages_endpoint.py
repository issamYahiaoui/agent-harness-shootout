"""A local Anthropic Messages API endpoint that answers through the `ChatModel` port.

The Claude Agent SDK runs the Claude Code CLI, which talks to the Messages API over HTTP.
Pointing its base URL here (contract C4) lets the scripted fake, or any `ChatModel`, play
the model, the same way the other SDK adapters drive the port in-process (ADR 0002).

Only the subset of the API the CLI uses for a tool loop is modelled: text, tool_use and
tool_result blocks, streamed as one server-sent event per block. Requests are validated with
Pydantic; unknown fields are ignored.
"""

import asyncio
import json
import socket
from collections.abc import AsyncGenerator, Awaitable, Callable, Generator, Iterator
from contextlib import asynccontextmanager, contextmanager
from typing import Any, Literal, override

import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict

from shootout.domain.messages import Message, ModelResponse, Role, ToolCall, ToolSpec
from shootout.domain.trajectory import JsonValue


class _Lenient(BaseModel):
    model_config = ConfigDict(extra="ignore")


class ContentBlock(_Lenient):
    type: str
    text: str | None = None
    id: str | None = None
    name: str | None = None
    input: dict[str, JsonValue] | None = None
    tool_use_id: str | None = None
    content: str | list["ContentBlock"] | None = None
    is_error: bool | None = None


class ApiMessage(_Lenient):
    role: Literal["user", "assistant", "system"]
    content: str | list[ContentBlock]


class ApiTool(_Lenient):
    name: str
    description: str = ""
    input_schema: dict[str, JsonValue] | None = None


class MessagesRequest(_Lenient):
    model: str
    messages: list[ApiMessage]
    system: str | list[ContentBlock] | None = None
    tools: list[ApiTool] = []
    stream: bool = False


type Responder = Callable[[list[Message], list[ToolSpec]], Awaitable[ModelResponse]]
"""Answers one request. Tool names arrive and leave without the endpoint's prefix."""


def to_domain(request: MessagesRequest) -> list[Message]:
    converted: list[Message] = []
    if request.system:
        converted.append(Message(Role.SYSTEM, _text(request.system)))
    for message in request.messages:
        blocks = (
            [ContentBlock(type="text", text=message.content)]
            if isinstance(message.content, str)
            else message.content
        )
        if message.role == "assistant":
            calls = tuple(
                ToolCall(b.id or "", b.name or "", b.input or {})
                for b in blocks
                if b.type == "tool_use"
            )
            converted.append(Message(Role.ASSISTANT, _text(blocks), calls))
            continue
        for block in blocks:
            if block.type == "tool_result":
                result = _text(block.content or "")
                converted.append(Message(Role.TOOL, result, tool_call_id=block.tool_use_id))
        text = _text(blocks)
        if text:
            converted.append(Message(Role(message.role), text))
    return converted


def _text(content: str | list[ContentBlock]) -> str:
    if isinstance(content, str):
        return content
    return "\n".join(b.text for b in content if b.type == "text" and b.text)


def response_body(response: ModelResponse, model: str, prefix: str) -> dict[str, Any]:
    content: list[dict[str, Any]] = []
    if response.text:
        content.append({"type": "text", "text": response.text})
    content.extend(
        {"type": "tool_use", "id": c.id, "name": prefix + c.name, "input": c.arguments}
        for c in response.tool_calls
    )
    usage = response.usage
    return {
        "id": "msg_shootout",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": content,
        "stop_reason": "tool_use" if response.tool_calls else "end_turn",
        "stop_sequence": None,
        "usage": {
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "cache_read_input_tokens": usage.cached_tokens,
        },
    }


def stream_events(body: dict[str, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    """The events of a streamed response, one delta per content block."""
    start: dict[str, Any] = {**body, "content": [], "stop_reason": None}
    start["usage"] = {**body["usage"], "output_tokens": 0}
    yield "message_start", {"type": "message_start", "message": start}
    for index, block in enumerate(body["content"]):
        opening: dict[str, Any]
        if block["type"] == "text":
            opening = {"type": "text", "text": ""}
            delta = {"type": "text_delta", "text": block["text"]}
        else:
            opening = {**block, "input": {}}
            delta = {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}
        yield (
            "content_block_start",
            {
                "type": "content_block_start",
                "index": index,
                "content_block": opening,
            },
        )
        yield "content_block_delta", {"type": "content_block_delta", "index": index, "delta": delta}
        yield "content_block_stop", {"type": "content_block_stop", "index": index}
    yield (
        "message_delta",
        {
            "type": "message_delta",
            "delta": {"stop_reason": body["stop_reason"], "stop_sequence": None},
            "usage": {"output_tokens": body["usage"]["output_tokens"]},
        },
    )
    yield "message_stop", {"type": "message_stop"}


def build_app(respond: Responder, tool_prefix: str) -> FastAPI:
    """`tool_prefix` marks the tools that belong to the run; other tools are hidden."""
    app = FastAPI()

    @app.post("/v1/messages")
    async def messages(request: MessagesRequest) -> Response:
        specs = [
            ToolSpec(t.name.removeprefix(tool_prefix), t.description, t.input_schema or {})
            for t in request.tools
            if t.name.startswith(tool_prefix)
        ]
        try:
            response = await respond(to_domain(request), specs)
        except Exception as exc:  # the harness reads the cause from the endpoint
            error = {"type": "invalid_request_error", "message": f"{type(exc).__name__}: {exc}"}
            return JSONResponse({"type": "error", "error": error}, status_code=400)
        body = response_body(response, request.model, tool_prefix)
        if not request.stream:
            return JSONResponse(body)
        events = "".join(
            f"event: {name}\ndata: {json.dumps(data)}\n\n" for name, data in stream_events(body)
        )
        return Response(events, media_type="text/event-stream")

    return app


class _QuietServer(uvicorn.Server):
    """Leaves signal handling to the host process."""

    @override
    @contextmanager
    def capture_signals(self) -> Generator[None]:
        yield


@asynccontextmanager
async def serve_messages_endpoint(respond: Responder, tool_prefix: str) -> AsyncGenerator[str]:
    """Serve the endpoint on a free local port for the duration of the block; yields its URL."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    config = uvicorn.Config(
        build_app(respond, tool_prefix),
        log_level="warning",
        lifespan="off",
        access_log=False,
        # A run that timed out may leave a request waiting on the model; cancel it on exit.
        timeout_graceful_shutdown=1,
    )
    server = _QuietServer(config)
    task = asyncio.create_task(server.serve(sockets=[sock]))
    try:
        while not server.started:
            if task.done():
                await task  # surfaces the startup error
            await asyncio.sleep(0.005)
        yield f"http://127.0.0.1:{sock.getsockname()[1]}"
    finally:
        server.should_exit = True
        await task
        sock.close()
