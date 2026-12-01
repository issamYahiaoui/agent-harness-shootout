"""A benchmark task and the limits a run must respect."""

from dataclasses import dataclass

from shootout.domain.checkers import Checker


@dataclass(frozen=True, slots=True)
class Task:
    id: str
    prompt: str
    checker: Checker
    expected_tools: tuple[str, ...]
    """Tool names a correct solution calls, in order. Documents intent; not enforced."""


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
