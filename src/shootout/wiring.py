"""Composition shared by the CLI and the API: adapters wired into the ports, with telemetry
wrapped around them when a collector is reachable."""

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncEngine

from shootout.adapters.events.memory import InMemoryRunEvents
from shootout.adapters.events.postgres import PostgresRunEvents
from shootout.adapters.harnesses.registry import create_harness
from shootout.adapters.models.openai_compatible import OpenAICompatibleModelSource, Pricing
from shootout.adapters.models.scripted import ScriptedModelSource
from shootout.adapters.telemetry.otel import (
    OtelRunObserver,
    Providers,
    TracedHarness,
    TracedModelSource,
    TracedToolEnvironment,
    collector_reachable,
    start_otlp,
)
from shootout.adapters.tools.mcp_toolbox import McpToolEnvironment
from shootout.application.events import RunEvents
from shootout.application.ports import (
    AgentHarness,
    ModelSource,
    NoRunObserver,
    RunObserver,
    ToolEnvironment,
)
from shootout.domain.errors import UnknownModelError
from shootout.domain.task import ToolExecution
from shootout.settings import Settings
from shootout.suite.scripts import SCRIPTS

log = logging.getLogger("shootout")


@dataclass
class Wiring:
    models: Mapping[str, ModelSource]
    """Every model a run may use, by kind: always `scripted`, plus the configured one."""
    default_model: str
    tools: ToolEnvironment
    observer: RunObserver = field(default_factory=NoRunObserver)
    providers: Providers | None = None
    decorate: Callable[[AgentHarness], AgentHarness] = lambda harness: harness
    tool_execution: ToolExecution = ToolExecution.SEQUENTIAL

    def harness_for(self, name: str, model: str | None = None) -> AgentHarness:
        kind = model or self.default_model
        source = self.models.get(kind)
        if source is None:
            raise UnknownModelError(kind, sorted(self.models))
        return self.decorate(create_harness(name, source, self.tool_execution))

    def close(self) -> None:
        if self.providers is not None:
            self.providers.shutdown()


NO_KEY = "unused"
"""Sent when no key is configured; local OpenAI-compatible servers ignore it."""


def model_source(settings: Settings) -> ModelSource:
    """The scripted fake by default; a real provider when `SHOOTOUT_MODEL` asks for one."""
    if settings.model == "scripted":
        return ScriptedModelSource(SCRIPTS, delay_s=settings.model_delay_s)
    # Settings rejects openai-compatible without these two.
    assert settings.model_base_url
    assert settings.model_name
    key = settings.model_api_key
    return OpenAICompatibleModelSource(
        base_url=settings.model_base_url,
        api_key=key.get_secret_value() if key else NO_KEY,
        model=settings.model_name,
        provider=settings.model_provider,
        pricing=Pricing(settings.model_input_cost_per_mtok, settings.model_output_cost_per_mtok),
    )


def wire(
    settings: Settings,
    models: ModelSource,
    fixture_base_url: str,
    tool_execution: ToolExecution = ToolExecution.SEQUENTIAL,
) -> Wiring:
    """`models` is the configured model; the scripted fake is always available beside it, so a
    public demo can pin a run to it and spend no tokens."""
    available: dict[str, ModelSource] = {
        "scripted": ScriptedModelSource(SCRIPTS, delay_s=settings.model_delay_s),
        settings.model: models,
    }
    tools: ToolEnvironment = McpToolEnvironment(fixture_base_url)
    endpoint = settings.otel_endpoint
    if not endpoint or not collector_reachable(endpoint):
        if endpoint:
            log.info("telemetry off: no collector at %s", endpoint)
        return Wiring(available, settings.model, tools, tool_execution=tool_execution)
    providers, instruments = start_otlp(endpoint, "shootout", settings.git_commit)
    log.info("telemetry on: exporting OTLP to %s", endpoint)
    return Wiring(
        models={kind: TracedModelSource(source, instruments) for kind, source in available.items()},
        default_model=settings.model,
        tools=TracedToolEnvironment(tools, instruments),
        observer=OtelRunObserver(instruments),
        providers=providers,
        decorate=lambda harness: TracedHarness(harness, instruments),
        tool_execution=tool_execution,
    )


def live_events(settings: Settings, engine: AsyncEngine) -> RunEvents:
    """In Postgres when the runs are, so every replica can stream every run."""
    if settings.live_events == "postgres" or (
        settings.live_events == "auto" and engine.dialect.name == "postgresql"
    ):
        return PostgresRunEvents(engine)
    return InMemoryRunEvents()
