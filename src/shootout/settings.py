"""Runtime configuration, read from the environment (prefix `SHOOTOUT_`) and `.env`."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SHOOTOUT_", env_file=".env", extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./shootout.db"
    """SQLAlchemy async URL. Postgres: postgresql+psycopg://user:pass@host:5432/db"""
    cors_origins: list[str] = ["http://localhost:3000"]
    max_turns: int = Field(default=10, ge=1, le=50)
    timeout_s: float = Field(default=60.0, gt=0, le=600)
    model_delay_s: float = Field(default=0.0, ge=0, le=10)
    """Fixed delay added to every scripted model turn, so a live demo is watchable."""
    otel_endpoint: str | None = None
    """OTLP/HTTP collector base URL, e.g. http://lgtm:4318. Telemetry stays off when it is
    unset or nothing listens there (the `obs` compose profile is down)."""
    git_commit: str = "unknown"
    """Attached to evaluation events so Grafana can show quality per commit."""
