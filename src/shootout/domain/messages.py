"""Provider-neutral chat messages, as exchanged between a harness and a chat model."""

from dataclasses import dataclass, field
from enum import StrEnum

from shootout.domain.trajectory import JsonValue, Usage


class Role(StrEnum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


@dataclass(frozen=True, slots=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, JsonValue]


@dataclass(frozen=True, slots=True)
class Message:
    role: Role
    content: str = ""
    tool_calls: tuple[ToolCall, ...] = ()
    tool_call_id: str | None = None
    """Set on tool messages: the call this message answers."""


@dataclass(frozen=True, slots=True)
class ToolSpec:
    """Contract C2 without the callable: what a model is told about a tool."""

    name: str
    description: str
    parameters: dict[str, JsonValue]
    read_only: bool = False
    """The tool changes nothing (MCP `readOnlyHint`), so calls to it may safely overlap."""


@dataclass(frozen=True, slots=True)
class ModelResponse:
    """One model turn: text, tool calls, or both."""

    text: str = ""
    tool_calls: tuple[ToolCall, ...] = ()
    usage: Usage = field(default_factory=Usage)

    @property
    def is_final(self) -> bool:
        return not self.tool_calls


@dataclass(frozen=True, slots=True)
class TextDelta:
    """A piece of the answer text, as the model writes it."""

    text: str


@dataclass(frozen=True, slots=True)
class ToolCallDelta:
    """A piece of one tool call. `index` says which call; its id and name arrive first."""

    index: int
    id: str = ""
    name: str = ""
    arguments: str = ""
    """A fragment of the arguments as JSON text."""


type StreamEvent = TextDelta | ToolCallDelta | ModelResponse
"""What a streamed model turn yields: deltas as they are written, then the whole response last.

Only that last `ModelResponse` carries usage and validated tool calls; deltas are for showing
progress and timing the first chunk.
"""
