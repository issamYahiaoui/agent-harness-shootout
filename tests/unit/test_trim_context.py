from shootout.adapters.harnesses.baseline import render_outcome, trim_context
from shootout.application.ports import ToolOutcome
from shootout.domain.messages import Message, Role, ToolCall


def exchange(n: int, size: int) -> list[Message]:
    call = ToolCall(id=f"c{n}", name="fetch", arguments={"path": f"/{n}"})
    return [
        Message(Role.ASSISTANT, tool_calls=(call,)),
        Message(Role.TOOL, "x" * size, tool_call_id=f"c{n}"),
    ]


HEAD = [Message(Role.SYSTEM, "sys"), Message(Role.USER, "task")]


def test_keeps_everything_under_budget() -> None:
    messages = HEAD + exchange(1, 10) + exchange(2, 10)
    context = trim_context(messages, 10_000)
    assert context.messages == messages
    assert (context.exchanges_dropped, context.chars_dropped) == (0, 0)


def test_drops_oldest_exchanges_whole_and_says_so() -> None:
    messages = HEAD + exchange(1, 500) + exchange(2, 500) + exchange(3, 500)
    context = trim_context(messages, 700)
    trimmed = context.messages
    assert trimmed[:2] == HEAD
    assert trimmed[2] == Message(Role.USER, "[2 earlier tool exchange(s) trimmed]")
    assert trimmed[3:] == exchange(3, 500)


def test_reports_what_was_dropped_and_what_was_sent() -> None:
    messages = HEAD + exchange(1, 500) + exchange(2, 500) + exchange(3, 500)
    context = trim_context(messages, 700)
    call_chars = len("fetch") + len('{"path": "/1"}')
    assert context.exchanges_dropped == 2
    assert context.chars_dropped == 2 * (500 + call_chars)
    note = len("[2 earlier tool exchange(s) trimmed]")
    assert context.chars == len("sys") + len("task") + note + 500 + call_chars
    assert context.chars <= 700


def test_never_drops_the_latest_exchange_or_orphans_a_tool_result() -> None:
    messages = HEAD + exchange(1, 5_000)
    trimmed = trim_context(messages, 10).messages
    assert trimmed == messages
    for index, message in enumerate(trimmed):
        if message.role is Role.TOOL:
            previous = trimmed[index - 1]
            assert previous.role in (Role.ASSISTANT, Role.TOOL)


def test_render_outcome() -> None:
    assert render_outcome(ToolOutcome({"a": 1})) == '{"a": 1}'
    assert render_outcome(ToolOutcome("plain")) == "plain"
    assert render_outcome(ToolOutcome(None, "bad path")) == "ERROR: bad path"
