"""The result of one run, shaped as contract C1 (trajectory schema version 1)."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

SCHEMA_VERSION = "1"

type JsonValue = str | int | float | bool | list[JsonValue] | dict[str, JsonValue] | None


class StopReason(StrEnum):
    COMPLETED = "completed"
    STEP_LIMIT = "step_limit"
    TIMEOUT = "timeout"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    cost_usd: float = 0.0

    def __add__(self, other: "Usage") -> "Usage":
        return Usage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cached_tokens=self.cached_tokens + other.cached_tokens,
            cost_usd=self.cost_usd + other.cost_usd,
        )


@dataclass(frozen=True, slots=True)
class Step:
    index: int
    name: str
    arguments: dict[str, JsonValue]
    result: JsonValue
    error: str | None
    duration_ms: int
    type: str = "tool_call"
    started_ms: int = 0
    """When the call started, in ms after the run started. Shows which calls overlapped.
    Not part of C1, so a trajectory read back from C1 has 0 here."""

    @property
    def ended_ms(self) -> int:
        return self.started_ms + self.duration_ms


def peak_concurrency(steps: Sequence[Step]) -> int:
    """The most tool calls that were running at the same moment (0 without steps).

    A call counts as running from `started_ms` up to, not including, `ended_ms`; the peak is
    always reached as some call starts, so only start times need checking.
    """
    return max(
        (
            1
            + sum(
                1
                for j, other in enumerate(steps)
                if j != i and other.started_ms <= step.started_ms < other.ended_ms
            )
            for i, step in enumerate(steps)
        ),
        default=0,
    )


@dataclass(frozen=True, slots=True)
class ContextTrim:
    """Before model request `turn` (1-based), the harness left old tool exchanges out.

    An exchange is one assistant turn and the tool results that answer it. `chars` is how much
    text was left out, `kept_chars` how much was sent. Not part of C1.
    """

    turn: int
    exchanges: int
    chars: int
    kept_chars: int


@dataclass(frozen=True, slots=True)
class RunResult:
    run_id: str
    task_id: str
    harness: str
    model: str
    steps: tuple[Step, ...]
    final_answer: str
    stop_reason: StopReason
    usage: Usage
    duration_ms: int
    error: str | None = field(default=None)
    """Why the run failed when `stop_reason` is `error`. Not part of C1."""
    context_trims: tuple[ContextTrim, ...] = ()
    """Every request the harness sent with part of the conversation left out. Not part of C1."""

    @property
    def trimmed_exchanges(self) -> int:
        """Tool exchanges left out, summed over requests (one exchange left out twice counts 2)."""
        return sum(trim.exchanges for trim in self.context_trims)

    def to_c1(self) -> dict[str, Any]:
        """Serialise as a C1 trajectory document."""
        return {
            "schema_version": SCHEMA_VERSION,
            "run_id": self.run_id,
            "task_id": self.task_id,
            "harness": self.harness,
            "model": self.model,
            "steps": [
                {
                    "index": step.index,
                    "type": step.type,
                    "name": step.name,
                    "arguments": step.arguments,
                    "result": step.result,
                    "error": step.error,
                    "duration_ms": step.duration_ms,
                }
                for step in self.steps
            ],
            "final_answer": self.final_answer,
            "stop_reason": self.stop_reason.value,
            "usage": {
                "input_tokens": self.usage.input_tokens,
                "output_tokens": self.usage.output_tokens,
                "cached_tokens": self.usage.cached_tokens,
                "cost_usd": self.usage.cost_usd,
            },
            "duration_ms": self.duration_ms,
        }
