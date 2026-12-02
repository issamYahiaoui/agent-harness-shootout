"""`UsageLedger` over SQLAlchemy's async engine (Postgres; SQLite locally and in tests)."""

from datetime import UTC, datetime
from typing import override

from sqlalchemy import delete, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from shootout.adapters.persistence.tables import AdmissionRow, TokenUsageRow
from shootout.application.ports import UsageLedger


class SqlUsageLedger(UsageLedger):
    def __init__(self, engine: AsyncEngine) -> None:
        self._sessions = async_sessionmaker(engine, expire_on_commit=False)
        self._dialect = engine.dialect.name

    @override
    async def admissions_since(self, client: str, since: datetime) -> list[datetime]:
        query = select(AdmissionRow.admitted_at).where(
            AdmissionRow.client == client, AdmissionRow.admitted_at >= since
        )
        async with self._sessions() as session:
            return [_utc(at) for at in (await session.scalars(query)).all()]

    @override
    async def admit(self, client: str, at: datetime, forget_before: datetime) -> None:
        async with self._sessions.begin() as session:
            await session.execute(
                delete(AdmissionRow).where(
                    AdmissionRow.client == client, AdmissionRow.admitted_at < forget_before
                )
            )
            session.add(AdmissionRow(client=client, admitted_at=at))

    @override
    async def tokens_used(self, month: str) -> int:
        async with self._sessions() as session:
            row = await session.get(TokenUsageRow, month)
        return row.tokens if row is not None else 0

    @override
    async def add_tokens(self, month: str, tokens: int) -> None:
        """One atomic upsert, so concurrent runs never lose each other's tokens."""
        insert = postgresql.insert if self._dialect == "postgresql" else sqlite.insert
        statement = insert(TokenUsageRow).values(month=month, tokens=tokens)
        statement = statement.on_conflict_do_update(
            index_elements=[TokenUsageRow.month],
            set_={"tokens": TokenUsageRow.tokens + statement.excluded.tokens},
        )
        async with self._sessions.begin() as session:
            await session.execute(statement)


def _utc(at: datetime) -> datetime:
    """SQLite drops the zone; every stored time is UTC."""
    return at if at.tzinfo else at.replace(tzinfo=UTC)
