"""Quota rules: the sliding-window rate limit and the monthly token budget."""

from datetime import UTC, datetime, timedelta

import pytest

from shootout.application.quota import QuotaGate, client_key
from shootout.domain.quota import (
    BudgetExhaustedError,
    RateLimit,
    RateLimitedError,
    TokenBudget,
    month_key,
    next_month,
)
from shootout.domain.trajectory import Usage
from tests.memory_ledger import MemoryUsageLedger

NOW = datetime(2026, 12, 2, 10, 0, tzinfo=UTC)


def test_rate_limit_allows_up_to_max_runs_in_the_window() -> None:
    limit = RateLimit(max_runs=2, window_s=60)
    limit.check([NOW - timedelta(seconds=30)], NOW)
    with pytest.raises(RateLimitedError) as refused:
        limit.check([NOW - timedelta(seconds=50), NOW - timedelta(seconds=10)], NOW)
    assert refused.value.retry_after_s == pytest.approx(10)


def test_budget_refuses_once_spent_until_next_month() -> None:
    budget = TokenBudget(monthly_tokens=100)
    budget.check(99, NOW)
    with pytest.raises(BudgetExhaustedError) as refused:
        budget.check(100, NOW)
    assert NOW + timedelta(seconds=refused.value.retry_after_s) == datetime(2027, 1, 1, tzinfo=UTC)


def test_months() -> None:
    assert month_key(NOW) == "2026-12"
    assert next_month(datetime(2026, 3, 31, 23, 59, tzinfo=UTC)) == datetime(2026, 4, 1, tzinfo=UTC)


def test_invalid_quotas_are_rejected() -> None:
    with pytest.raises(ValueError, match="rate limit"):
        RateLimit(max_runs=0, window_s=60)
    with pytest.raises(ValueError, match="token budget"):
        TokenBudget(monthly_tokens=0)


async def test_gate_counts_per_client_and_forgets_after_the_window() -> None:
    now = [NOW]
    ledger = MemoryUsageLedger()
    gate = QuotaGate(ledger, rate_limit=RateLimit(1, 60), clock=lambda: now[0])
    await gate.admit("10.0.0.1")
    await gate.admit("10.0.0.2")
    with pytest.raises(RateLimitedError):
        await gate.admit("10.0.0.1")
    now[0] = NOW + timedelta(seconds=61)
    await gate.admit("10.0.0.1")
    assert "10.0.0.1" not in ledger.admissions
    assert len(ledger.admissions[client_key("10.0.0.1")]) == 1


async def test_gate_charges_input_and_output_tokens_to_the_month() -> None:
    ledger = MemoryUsageLedger()
    gate = QuotaGate(ledger, budget=TokenBudget(10), clock=lambda: NOW)
    await gate.admit("a")
    await gate.charge(Usage(input_tokens=6, output_tokens=4, cached_tokens=3))
    assert ledger.tokens == {"2026-12": 10}
    with pytest.raises(BudgetExhaustedError):
        await gate.admit("b")


async def test_gate_without_quotas_admits_everything() -> None:
    ledger = MemoryUsageLedger()
    gate = QuotaGate(ledger)
    for _ in range(5):
        await gate.admit("a")
    await gate.charge(Usage(100, 100))
    assert ledger.admissions == {}
    assert ledger.tokens == {}
