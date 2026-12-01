"""`RunRepository` over SQLAlchemy's async engine."""

from datetime import UTC, datetime
from typing import override

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from shootout.adapters.export.c1 import export_c1, import_c1
from shootout.adapters.persistence.tables import RunRow
from shootout.application.ports import RunRepository
from shootout.domain.scoring import RunRecord, RunStatus, ScoredRun


class SqlRunRepository(RunRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._sessions = async_sessionmaker(engine, expire_on_commit=False)

    @override
    async def add(self, record: RunRecord) -> None:
        async with self._sessions.begin() as session:
            session.add(
                RunRow(
                    id=record.id,
                    harness=record.harness,
                    task_id=record.task_id,
                    status=record.status.value,
                    created_at=record.created_at,
                )
            )

    @override
    async def finish(self, record_id: str, scored: ScoredRun) -> None:
        async with self._sessions.begin() as session:
            row = await session.get_one(RunRow, record_id)
            row.status = RunStatus.FINISHED.value
            row.finished_at = datetime.now(UTC)
            row.passed = scored.passed
            row.trajectory = export_c1(scored.result)
            row.error = scored.result.error

    @override
    async def get(self, record_id: str) -> RunRecord | None:
        async with self._sessions() as session:
            row = await session.get(RunRow, record_id)
        return _record(row) if row is not None else None

    @override
    async def finished(self) -> list[ScoredRun]:
        query = (
            select(RunRow)
            .where(RunRow.status == RunStatus.FINISHED.value)
            .order_by(RunRow.created_at)
        )
        async with self._sessions() as session:
            rows = (await session.scalars(query)).all()
        return [scored for row in rows if (scored := _scored(row)) is not None]


def _scored(row: RunRow) -> ScoredRun | None:
    if row.trajectory is None or row.passed is None:
        return None
    return ScoredRun(import_c1(row.trajectory, row.error), row.passed)


def _record(row: RunRow) -> RunRecord:
    created = row.created_at if row.created_at.tzinfo else row.created_at.replace(tzinfo=UTC)
    return RunRecord(
        id=row.id,
        harness=row.harness,
        task_id=row.task_id,
        created_at=created,
        status=RunStatus(row.status),
        scored=_scored(row),
    )
