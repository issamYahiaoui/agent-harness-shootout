"""A benchmark task and the limits a run must respect."""

from dataclasses import dataclass
from enum import StrEnum

from shootout.domain.checkers import Checker


@dataclass(frozen=True, slots=True)
class Task:
    id: str
    prompt: str
    checker: Checker
    expected_tools: tuple[str, ...]
    """Tool names a correct solution calls, in order. Documents intent; not enforced."""
    failing_steps: tuple[int, ...] = ()
    """Positions in `expected_tools` of calls that fail by design: the task tests recovery."""

    def __post_init__(self) -> None:
        if any(not 0 <= step < len(self.expected_tools) for step in self.failing_steps):
            raise ValueError("failing_steps must point into expected_tools")


@dataclass(frozen=True, slots=True)
class Limits:
    """Limits every harness enforces the same way.

    `max_turns` counts model requests. A run that needs one more request than this
    stops with `step_limit`. `timeout_s` bounds the wall time of the whole run.
    """

    max_turns: int = 10
    timeout_s: float = 60.0

    def __post_init__(self) -> None:
        if self.max_turns < 1:
            raise ValueError("max_turns must be at least 1")
        if self.timeout_s <= 0:
            raise ValueError("timeout_s must be positive")


class ToolExecution(StrEnum):
    """How a harness runs the tool calls the model asks for in one turn.

    `sequential` runs them one at a time in the model's order, so trajectories are identical
    from run to run. `parallel` lets each harness run them the way its SDK does by default,
    so the benchmark can show what that concurrency is worth.
    """

    SEQUENTIAL = "sequential"
    PARALLEL = "parallel"
