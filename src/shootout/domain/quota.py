"""Quotas for a public deployment: runs per client in a sliding window, tokens per month.

Pure rules over counts and timestamps; the ledger that stores them is a port.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from shootout.domain.errors import ShootoutError


class QuotaExceededError(ShootoutError):
    """A run was refused by a quota. `retry_after_s` says when asking again can succeed."""

    def __init__(self, message: str, retry_after_s: float) -> None:
        super().__init__(message)
        self.retry_after_s = max(retry_after_s, 0.0)


class RateLimitedError(QuotaExceededError):
    pass


class BudgetExhaustedError(QuotaExceededError):
    pass


@dataclass(frozen=True, slots=True)
class RateLimit:
    """At most `max_runs` runs per client in any `window_s` seconds."""

    max_runs: int
    window_s: float

    def __post_init__(self) -> None:
        if self.max_runs < 1 or self.window_s <= 0:
            raise ValueError("a rate limit needs max_runs >= 1 and window_s > 0")

    def window_start(self, now: datetime) -> datetime:
        return now - timedelta(seconds=self.window_s)

    def check(self, recent: Sequence[datetime], now: datetime) -> None:
        """`recent` holds the client's admissions since `window_start(now)`."""
        if len(recent) < self.max_runs:
            return
        frees_up = min(recent) + timedelta(seconds=self.window_s)
        raise RateLimitedError(
            f"rate limit: {self.max_runs} runs per {self.window_s:g} s",
            (frees_up - now).total_seconds(),
        )


@dataclass(frozen=True, slots=True)
class TokenBudget:
    """At most `monthly_tokens` model tokens (input plus output) per calendar month, UTC."""

    monthly_tokens: int

    def __post_init__(self) -> None:
        if self.monthly_tokens < 1:
            raise ValueError("a token budget needs monthly_tokens >= 1")

    def check(self, used: int, now: datetime) -> None:
        if used < self.monthly_tokens:
            return
        raise BudgetExhaustedError(
            f"monthly token budget of {self.monthly_tokens} is spent",
            (next_month(now) - now).total_seconds(),
        )


def month_key(at: datetime) -> str:
    """The budget period `at` falls in, e.g. `2026-12`."""
    return f"{at.year:04d}-{at.month:02d}"


def next_month(at: datetime) -> datetime:
    """Midnight on the first day of the month after `at`, in `at`'s time zone."""
    year, month = (at.year + 1, 1) if at.month == 12 else (at.year, at.month + 1)
    return at.replace(year=year, month=month, day=1, hour=0, minute=0, second=0, microsecond=0)
