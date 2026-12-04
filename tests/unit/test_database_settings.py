from typing import Literal

import pytest
from pydantic import ValidationError

from shootout.adapters.events.memory import InMemoryRunEvents
from shootout.adapters.events.postgres import PostgresRunEvents
from shootout.adapters.persistence.database import create_engine
from shootout.application.events import RunEvents
from shootout.settings import Settings
from shootout.wiring import live_events


@pytest.mark.parametrize(
    "url",
    [
        "postgres://u:p@ep-1.eu-central-1.aws.neon.tech/db?sslmode=require",
        "postgresql://u:p@ep-1.eu-central-1.aws.neon.tech/db?sslmode=require",
    ],
)
def test_a_plain_postgres_url_gets_the_psycopg_driver(url: str) -> None:
    settings = Settings(database_url=url)
    assert settings.database_url == (
        "postgresql+psycopg://u:p@ep-1.eu-central-1.aws.neon.tech/db?sslmode=require"
    )


@pytest.mark.parametrize(
    "url",
    [
        "sqlite+aiosqlite:///./shootout.db",
        "postgresql+psycopg://u:p@localhost:5432/db",
        "postgresql+asyncpg://u:p@localhost:5432/db",
    ],
)
def test_other_urls_are_kept(url: str) -> None:
    assert Settings(database_url=url).database_url == url


def test_postgres_live_events_need_a_postgres_database() -> None:
    with pytest.raises(ValidationError, match="SHOOTOUT_LIVE_EVENTS=postgres"):
        Settings(database_url="sqlite+aiosqlite:///x.db", live_events="postgres")


@pytest.mark.parametrize(
    ("url", "mode", "adapter"),
    [
        ("sqlite+aiosqlite:///x.db", "auto", InMemoryRunEvents),
        ("postgresql://u:p@localhost:5432/db", "auto", PostgresRunEvents),
        ("postgresql://u:p@localhost:5432/db", "memory", InMemoryRunEvents),
    ],
)
def test_live_events_follow_the_database(
    url: str, mode: Literal["auto", "memory"], adapter: type[RunEvents]
) -> None:
    settings = Settings(database_url=url, live_events=mode)
    assert isinstance(live_events(settings, create_engine(settings.database_url)), adapter)
