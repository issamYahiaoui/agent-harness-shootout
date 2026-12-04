import asyncio
import os
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import pytest
from sqlalchemy import text

from shootout.adapters.persistence.database import create_engine, upgrade
from shootout.adapters.tools.fixture_http import serve_fixtures
from shootout.adapters.tools.mcp_toolbox import FIXTURES, McpToolEnvironment


@pytest.fixture(scope="session")
def fixture_base_url() -> Generator[str]:
    with serve_fixtures(FIXTURES / "http") as base_url:
        yield base_url


@pytest.fixture
def tool_env(fixture_base_url: str) -> McpToolEnvironment:
    return McpToolEnvironment(fixture_base_url)


POSTGRES_URL = os.environ.get("SHOOTOUT_TEST_POSTGRES_URL")
"""Set to run the storage tests against Postgres too, e.g.
postgresql+psycopg://shootout@127.0.0.1:5432/shootout_test (CI sets it)."""


def _database_urls() -> list[str]:
    return ["sqlite", *(["postgres"] if POSTGRES_URL else [])]


@pytest.fixture(params=_database_urls())
def database_url(request: pytest.FixtureRequest, tmp_path: Path) -> Generator[str]:
    """A migrated, empty database."""
    if request.param == "sqlite":
        url = f"sqlite+aiosqlite:///{tmp_path / 'shootout.db'}"
        upgrade(url)
        yield url
        return
    assert POSTGRES_URL is not None
    with migrated_postgres(POSTGRES_URL) as url:
        yield url


@contextmanager
def migrated_postgres(url: str) -> Generator[str]:
    """The test database, emptied and migrated, and emptied again afterwards."""
    _drop_all(url)
    upgrade(url)
    try:
        yield url
    finally:
        _drop_all(url)


def _drop_all(url: str) -> None:
    async def drop() -> None:
        engine = create_engine(url)
        async with engine.begin() as connection:
            await connection.execute(
                text(
                    "DROP TABLE IF EXISTS "
                    "runs, run_admissions, token_usage, run_events, alembic_version"
                )
            )
        await engine.dispose()

    asyncio.run(drop())
