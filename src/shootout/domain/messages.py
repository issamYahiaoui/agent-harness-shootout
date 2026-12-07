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
