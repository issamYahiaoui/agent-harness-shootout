import pytest

from shootout.adapters.tools.calculator import CalculatorError, evaluate, tidy


@pytest.mark.parametrize(
    ("expression", "value"),
    [
        ("(1234 * 56) - 789", 68315),
        ("2 * 42.25 * 1.08", 91.26),
        ("-3 + +2", -1),
        ("7 // 2 + 7 % 2", 4),
        ("2 ** 10", 1024),
    ],
)
def test_evaluates_arithmetic(expression: str, value: float) -> None:
    assert tidy(evaluate(expression)) == value


@pytest.mark.parametrize(
    "expression",
    ["__import__('os')", "x + 1", "1 +", "True + 1", "1 / 0", "2 ** 1000", "[1][0]", "9" * 501],
)
def test_rejects_anything_but_arithmetic(expression: str) -> None:
    with pytest.raises(CalculatorError):
        evaluate(expression)


def test_tidy_turns_whole_floats_into_ints() -> None:
    assert tidy(4.0) == 4
    assert isinstance(tidy(4.0), int)
    assert tidy(0.1 + 0.2) == 0.3
