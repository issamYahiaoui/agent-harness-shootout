"""Answer checkers: each task states how its final answer is judged."""

import re
from dataclasses import dataclass
from typing import Protocol

_NUMBER = re.compile(r"-?\d[\d,]*(?:\.\d+)?|-?\.\d+")


class Checker(Protocol):
    @property
    def kind(self) -> str: ...

    def check(self, answer: str) -> bool: ...


def _normalise(text: str) -> str:
    return " ".join(text.strip().strip(".").casefold().split())


@dataclass(frozen=True, slots=True)
class ExactChecker:
    """The whole answer equals the expected text, ignoring case, spacing and a final period."""

    expected: str
    kind: str = "exact"

    def check(self, answer: str) -> bool:
        return _normalise(answer) == _normalise(self.expected)


@dataclass(frozen=True, slots=True)
class NumericChecker:
    """Some number in the answer is within `tolerance` of the expected value."""

    expected: float
    tolerance: float = 0.0
    kind: str = "numeric"

    def check(self, answer: str) -> bool:
        return any(
            abs(value - self.expected) <= self.tolerance for value in extract_numbers(answer)
        )


@dataclass(frozen=True, slots=True)
class ContainsChecker:
    """Every expected fragment appears in the answer, ignoring case."""

    fragments: tuple[str, ...]
    kind: str = "contains"

    def check(self, answer: str) -> bool:
        haystack = answer.casefold()
        return all(fragment.casefold() in haystack for fragment in self.fragments)


def extract_numbers(text: str) -> list[float]:
    """Every number written in `text`, with thousands separators removed."""
    return [float(match.replace(",", "")) for match in _NUMBER.findall(text)]
