"""The SQL run repository against a migrated database (SQLite, and Postgres when configured)."""

from datetime import UTC, datetime

from shootout.adapters.persistence.database import create_engine
from shootout.adapters.persistence.repository import SqlRunRepository
from shootout.domain.scoring import RunRecord, RunStatus, ScoredRun
from shootout.domain.trajectory import RunResult, Step, StopReason, Usage


def finished_result(run_id: str) -> RunResult:
    step = Step(0, "fetch", {"path": "/orders/A1"}, {"id": "A1", "items": [1, 2]}, None, 4)
    return RunResult(
        run_id, "t1", "baseline", "fake", (step,), "done", StopReason.COMPLETED, Usage(9, 3), 20
    )


async def test_stores_runs_and_lists_finished_ones_in_order(database_url: str) -> None:
    engine = create_engine(database_url)
    repository = SqlRunRepository(engine)
    try:
        first = RunRecord("a", "baseline", "t1", datetime(2026, 1, 1, tzinfo=UTC))
        second = RunRecord("b", "baseline", "t1", datetime(2026, 1, 2, tzinfo=UTC))
        running = RunRecord("c", "baseline", "t1", datetime(2026, 1, 3, tzinfo=UTC))
        for record in (second, first, running):
            await repository.add(record)
        await repository.finish("b", ScoredRun(finished_result("b"), passed=False))
        await repository.finish("a", ScoredRun(finished_result("a"), passed=True))

        stored = await repository.get("a")
        assert stored is not None
        assert stored.status is RunStatus.FINISHED
        assert stored.created_at == first.created_at
        assert stored.scored == ScoredRun(finished_result("a"), passed=True)

        pending = await repository.get("c")
        assert pending is not None
        assert (pending.status, pending.scored) == (RunStatus.RUNNING, None)

        assert [run.result.run_id for run in await repository.finished()] == ["a", "b"]
        assert await repository.get("missing") is None
    finally:
        await engine.dispose()
