"""A scripted conversation for the fake model: what it says on each turn of one task."""

from dataclasses import dataclass

from shootout.domain.trajectory import JsonValue


@dataclass(frozen=True, slots=True)
class ScriptedCall:
    name: str
    arguments: dict[str, JsonValue]


@dataclass(frozen=True, slots=True)
class ScriptedTurn:
    """Either tool calls (made in parallel within the turn) or a final answer."""

    calls: tuple[ScriptedCall, ...] = ()
    answer: str | None = None

    def __post_init__(self) -> None:
        if bool(self.calls) == (self.answer is not None):
            raise ValueError("a scripted turn has either calls or an answer, not both")


def calls(*pairs: tuple[str, dict[str, JsonValue]]) -> ScriptedTurn:
    return ScriptedTurn(calls=tuple(ScriptedCall(name, args) for name, args in pairs))


def answer(text: str) -> ScriptedTurn:
    return ScriptedTurn(answer=text)
