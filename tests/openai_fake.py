"""A local OpenAI-compatible chat completions server for tests: no network, no keys.

It either replays canned responses in order, or plays the scripted fake model so the whole
suite can run through the real HTTP adapter. A request with `"stream": true` gets the same
reply as server-sent chunks (see `chunks`). Every request is kept for inspection.

`python -m tests.openai_fake --port 8790` serves the scripted model until stopped, as a
keyless upstream for recording tapes (`scripts/tapes.sh`).
"""

import argparse
import asyncio
import json
import threading
from collections.abc import Callable, Generator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, override

from shootout.adapters.models.scripted import ScriptedModel
from shootout.domain.messages import Message, ModelResponse, Role
from shootout.domain.script import ScriptedTurn
from shootout.suite.scripts import SCRIPTS
from shootout.suite.tasks import TASKS

type Reply = tuple[int, dict[str, Any]]


@dataclass
class Recorded:
    path: str
    headers: dict[str, str]
    """Lower-cased names."""
    body: dict[str, Any]


@dataclass
class FakeServer:
    base_url: str
    requests: list[Recorded] = field(default_factory=list[Recorded])


def replay(*replies: Reply) -> Callable[[dict[str, Any]], Reply]:
    """Answer each request with the next canned reply."""
    queue = list(replies)
    return lambda _body: queue.pop(0)


class ScriptedCompletions:
    """Answers as the scripted model for the task whose prompt opens the conversation.

    A conversation with no assistant message yet starts a fresh script, so runs are independent
    as long as they do not overlap.
    """

    def __init__(self, scripts: Mapping[str, tuple[ScriptedTurn, ...]]) -> None:
        self._scripts = scripts
        self._models: dict[str, ScriptedModel] = {}

    def __call__(self, body: dict[str, Any]) -> Reply:
        messages = [_message(m) for m in body["messages"]]
        task_id = _task_for(messages)
        if task_id not in self._models or not any(m.role is Role.ASSISTANT for m in messages):
            self._models[task_id] = ScriptedModel(task_id, self._scripts.get(task_id, ()))
        try:
            response = asyncio.run(self._models[task_id].complete(messages, []))
        except Exception as exc:
            return 500, {"error": {"message": str(exc), "type": "server_error"}}
        return 200, completion(body["model"], response)


def completion(model: str, response: ModelResponse) -> dict[str, Any]:
    calls = [
        {
            "id": c.id,
            "type": "function",
            "function": {"name": c.name, "arguments": json.dumps(c.arguments)},
        }
        for c in response.tool_calls
    ]
    usage = response.usage
    return {
        "id": "chatcmpl-fake",
        "object": "chat.completion",
        "created": 0,
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": response.text or None,
                    **({"tool_calls": calls} if calls else {}),
                },
                "finish_reason": "tool_calls" if calls else "stop",
            }
        ],
        "usage": {
            "prompt_tokens": usage.input_tokens,
            "completion_tokens": usage.output_tokens,
            "total_tokens": usage.input_tokens + usage.output_tokens,
        },
    }


def chunks(reply: dict[str, Any]) -> list[dict[str, Any]]:
    """A completion as the chunks a streaming server sends: the role, the text in two pieces,
    each tool call as its id and name and then its arguments in two pieces, the finish reason,
    and the usage alone in the last chunk (as `stream_options.include_usage` asks)."""
    choice = reply["choices"][0]
    message = choice["message"]
    deltas: list[dict[str, Any]] = [{"role": "assistant", "content": ""}]
    text: str = message.get("content") or ""
    if text:
        middle = len(text) // 2
        deltas += [{"content": text[:middle]}, {"content": text[middle:]}]
    for index, call in enumerate(message.get("tool_calls", [])):
        function = call["function"]
        start = {"index": index, "id": call["id"], "type": "function"}
        deltas.append(
            {"tool_calls": [{**start, "function": {"name": function["name"], "arguments": ""}}]}
        )
        arguments: str = function["arguments"]
        middle = len(arguments) // 2
        for piece in (arguments[:middle], arguments[middle:]):
            deltas.append({"tool_calls": [{"index": index, "function": {"arguments": piece}}]})
    base = {k: reply[k] for k in ("id", "created", "model")} | {"object": "chat.completion.chunk"}
    out = [{**base, "choices": [{"index": 0, "delta": d, "finish_reason": None}]} for d in deltas]
    finish: dict[str, Any] = {"index": 0, "delta": {}, "finish_reason": choice["finish_reason"]}
    out.append({**base, "choices": [finish]})
    out.append({**base, "choices": [], "usage": reply.get("usage")})
    return out


def _message(raw: dict[str, Any]) -> Message:
    content = raw.get("content") or ""
    if isinstance(content, list):  # content parts
        content = "".join(str(part.get("text", "")) for part in content)  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType, reportUnknownVariableType]
    return Message(Role(raw["role"]), str(content))  # pyright: ignore[reportUnknownArgumentType]


def _task_for(messages: list[Message]) -> str:
    first_user = next((m.content for m in messages if m.role is Role.USER), "")
    return next((t.id for t in TASKS if t.prompt in first_user), "probe")


@contextmanager
def serve(answer: Callable[[dict[str, Any]], Reply], port: int = 0) -> Generator[FakeServer]:
    """Serve `POST /v1/chat/completions` on `port` (0: a free one) and yield the server."""
    lock = threading.Lock()
    fake = FakeServer(base_url="")

    class Handler(BaseHTTPRequestHandler):
        @override
        def log_message(self, format: str, *args: object) -> None:
            return

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body: dict[str, Any] = json.loads(self.rfile.read(length))
            with lock:
                fake.requests.append(
                    Recorded(self.path, {k.lower(): v for k, v in self.headers.items()}, body)
                )
                status, reply = answer(body) if self.path == "/v1/chat/completions" else (404, {})
            if status == 200 and body.get("stream"):
                events = (f"data: {json.dumps(c)}\n\n" for c in chunks(reply))
                data = ("".join(events) + "data: [DONE]\n\n").encode()
                content_type = "text/event-stream"
            else:
                data = json.dumps(reply).encode()
                content_type = "application/json"
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    fake.base_url = f"http://127.0.0.1:{server.server_address[1]}/v1"
    try:
        yield fake
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Serve the scripted model as chat completions.")
    parser.add_argument("--port", type=int, default=8790)
    args = parser.parse_args(argv)
    with serve(ScriptedCompletions(SCRIPTS), args.port) as fake:
        print(f"scripted model at {fake.base_url}", flush=True)
        threading.Event().wait()


if __name__ == "__main__":
    main()
