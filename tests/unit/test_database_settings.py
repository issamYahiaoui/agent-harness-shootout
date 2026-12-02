import pytest

from shootout.settings import Settings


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
