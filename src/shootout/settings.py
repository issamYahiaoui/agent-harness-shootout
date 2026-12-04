"""Runtime configuration, read from the environment (prefix `SHOOTOUT_`) and `.env`."""

from typing import Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SHOOTOUT_", env_file=".env", extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./shootout.db"
    """SQLAlchemy async URL. Postgres: postgresql+psycopg://user:pass@host:5432/db. A plain
    `postgres://` or `postgresql://` URL, as Neon and most hosts hand out, gets the psycopg
    driver; query parameters such as `sslmode=require` pass through to libpq."""
    live_events: Literal["auto", "memory", "postgres"] = "auto"
    """Where live run events are kept. `postgres` lets every replica stream every run (it needs
    a Postgres `database_url`); `memory` keeps them in the process that runs the run. `auto`
    picks `postgres` on a Postgres database and `memory` otherwise."""
    cors_origins: list[str] = ["http://localhost:3000"]
    max_turns: int = Field(default=10, ge=1, le=50)
    timeout_s: float = Field(default=60.0, gt=0, le=600)
    model: Literal["scripted", "openai-compatible"] = "scripted"
    """Which model plays the agent: the keyless scripted fake, or a real provider."""
    model_delay_s: float = Field(default=0.0, ge=0, le=10)
    """Fixed delay added to every scripted model turn, so a live demo is watchable."""
    model_base_url: str | None = None
    """OpenAI-compatible base URL (contract C4), e.g. https://api.openai.com/v1."""
    model_api_key: SecretStr | None = None
    """Sent as the bearer token. Local servers that need no key can leave it unset."""
    model_name: str | None = None
    """The model id the provider expects, e.g. gpt-5-mini or llama3.2."""
    model_provider: str = "openai"
    """Reported as `gen_ai.provider.name`."""
    model_input_cost_per_mtok: float = Field(default=0.0, ge=0)
    model_output_cost_per_mtok: float = Field(default=0.0, ge=0)
    """USD per million tokens, used for `cost_usd`. Zero reports a cost of 0."""
    rate_limit_runs: int | None = Field(default=None, ge=1)
    """Runs one client may start per `rate_limit_window_s`. Unset: no rate limit."""
    rate_limit_window_s: float = Field(default=3600.0, gt=0)
    monthly_token_budget: int | None = Field(default=None, ge=1)
    """Model tokens (input plus output) all runs may spend per calendar month, UTC. Unset: no
    budget. Past either quota, `POST /runs` answers 429."""
    max_body_bytes: int = Field(default=4096, ge=256)
    """Larger request bodies get 413. A run request is well under 200 bytes."""
    client_ip_header: str | None = None
    """Header carrying the client address behind a proxy, e.g. cf-connecting-ip on Cloudflare.
    Only set it when the proxy overwrites the header; unset, the socket peer is used."""
    otel_endpoint: str | None = None
    """OTLP/HTTP collector base URL, e.g. http://lgtm:4318. Telemetry stays off when it is
    unset or nothing listens there (the `obs` compose profile is down)."""
    git_commit: str = "unknown"
    """Attached to evaluation events so Grafana can show quality per commit."""

    @field_validator("database_url")
    @classmethod
    def _postgres_uses_psycopg(cls, url: str) -> str:
        for scheme in ("postgres://", "postgresql://"):
            if url.startswith(scheme):
                return "postgresql+psycopg://" + url.removeprefix(scheme)
        return url

    @model_validator(mode="after")
    def _real_model_is_configured(self) -> Self:
        if self.model == "openai-compatible" and not (self.model_base_url and self.model_name):
            raise ValueError(
                "SHOOTOUT_MODEL=openai-compatible needs SHOOTOUT_MODEL_BASE_URL "
                "and SHOOTOUT_MODEL_NAME"
            )
        if self.live_events == "postgres" and not self.database_url.startswith("postgresql"):
            raise ValueError("SHOOTOUT_LIVE_EVENTS=postgres needs a Postgres SHOOTOUT_DATABASE_URL")
        return self
