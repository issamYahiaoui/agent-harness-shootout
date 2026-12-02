"""Use case: admit a run against the quotas, then charge its tokens to the monthly budget."""

import hashlib
from collections.abc import Callable
from datetime import UTC, datetime

from shootout.application.ports import UsageLedger
from shootout.domain.quota import RateLimit, TokenBudget, month_key
from shootout.domain.trajectory import Usage

type Clock = Callable[[], datetime]


def _utc_now() -> datetime:
    return datetime.now(UTC)


def client_key(address: str) -> str:
    """Clients are stored as a hash of their address, never the address itself."""
    return hashlib.sha256(address.encode()).hexdigest()


class QuotaGate:
    """Either quota may be off (`None`).

    Check and record are two statements, so concurrent requests from one client can overshoot
    the rate limit by the number in flight; runs in flight can overshoot the budget by their own
    tokens, since a run is charged when it finishes. Both stay bounded by the step limit.
    """

    def __init__(
        self,
        ledger: UsageLedger,
        rate_limit: RateLimit | None = None,
        budget: TokenBudget | None = None,
        clock: Clock = _utc_now,
    ) -> None:
        self._ledger = ledger
        self._rate_limit = rate_limit
        self._budget = budget
        self._clock = clock

    async def admit(self, address: str) -> None:
        """Raises `RateLimitedError` or `BudgetExhaustedError`; records the admission otherwise."""
        now = self._clock()
        if self._budget is not None:
            self._budget.check(await self._ledger.tokens_used(month_key(now)), now)
        if self._rate_limit is None:
            return
        client = client_key(address)
        since = self._rate_limit.window_start(now)
        self._rate_limit.check(await self._ledger.admissions_since(client, since), now)
        await self._ledger.admit(client, now, forget_before=since)

    async def charge(self, usage: Usage) -> None:
        if self._budget is None:
            return
        tokens = usage.input_tokens + usage.output_tokens
        if tokens > 0:
            await self._ledger.add_tokens(month_key(self._clock()), tokens)
