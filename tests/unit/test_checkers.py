import pytest

from shootout.domain.checkers import (
    ContainsChecker,
    ExactChecker,
    NumericChecker,
    extract_numbers,
)


@pytest.mark.parametrize(
    ("answer", "expected"),
    [("dock 7 closed", True), ("  Dock 7   CLOSED. ", True), ("dock 7 is closed", False)],
)
def test_exact_ignores_case_spacing_and_final_period(answer: str, expected: bool) -> None:
    assert ExactChecker("dock 7 closed").check(answer) is expected


def test_numeric_finds_a_number_within_tolerance() -> None:
    checker = NumericChecker(91.26, tolerance=0.01)
    assert checker.check("It is worth 91.27 USD.")
    assert not checker.check("It is worth 91.30 USD.")
    assert not checker.check("no number here")


def test_numeric_reads_thousands_separators_and_negatives() -> None:
    assert NumericChecker(10050).check("10,050 pallets")
    assert extract_numbers("-3 and 1,234.5 and .5") == [-3.0, 1234.5, 0.5]


def test_contains_needs_every_fragment() -> None:
    checker = ContainsChecker(("A100", "A102"))
    assert checker.check("open: a100, a102")
    assert not checker.check("open: A100")


def test_checkers_expose_their_kind() -> None:
    assert [c.kind for c in (ExactChecker("x"), NumericChecker(1), ContainsChecker(()))] == [
        "exact",
        "numeric",
        "contains",
    ]
