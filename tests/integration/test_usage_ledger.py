"""The SQL usage ledger against a migrated database (SQLite, and Postgres when configured)."""

import asyncio
from datetime import UTC, datetime, timedelta

from shootout.adapters.persistence.database import create_engine
from shootout.adapters.persistence.usage_ledger import SqlUsageLedger

NOW = datetime(2026, 12, 2, 10, 0, tzinfo=UTC)


async def test_admissions_are_counted_per_client_and_pruned(database_url: str) -> None:
    engine = create_engine(database_url)
    ledger = SqlUsageLedger(engine)
    try:
        old = NOW - timedelta(hours=2)
        await ledger.admit("a", old, forget_before=old - timedelta(hours=1))
        await ledger.admit("a", NOW, forget_before=NOW - timedelta(hours=1))
        await ledger.admit("b", NOW, forget_before=NOW - timedelta(hours=1))
        assert await ledger.admissions_since("a", NOW - timedelta(hours=3)) == [NOW]
        assert await ledger.admissions_since("a", NOW - timedelta(seconds=1)) == [NOW]
        assert await ledger.admissions_since("c", old) == []
    finally:
        await engine.dispose()


async def test_tokens_add_up_per_month_under_concurrency(database_url: str) -> None:
    engine = create_engine(database_url)
    ledger = SqlUsageLedger(engine)
    try:
        assert await ledger.tokens_used("2026-12") == 0
        await asyncio.gather(*(ledger.add_tokens("2026-12", 5) for _ in range(10)))
        await ledger.add_tokens("2027-01", 7)
        assert await ledger.tokens_used("2026-12") == 50
        assert await ledger.tokens_used("2027-01") == 7
    finally:
        await engine.dispose()
