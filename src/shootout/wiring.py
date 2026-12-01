"""Composition shared by the CLI and the API: adapters wired into the ports, with telemetry
wrapped around them when a collector is reachable."""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field

from shootout.adapters.harnesses.registry import create_harness
from shootout.adapters.models.openai_compatible import OpenAICompatibleModelSource, Pricing
from shootout.adapters.models.scripted import ScriptedModelSource
from shootout.adapters.telemetry.otel import (
    Instruments,
    OtelRunObserver,
    Providers,
    TracedHarness,
    TracedModelSource,
    TracedToolEnvironment,
    collector_reachable,
    start_otlp,
)
from shootout.adapters.tools.mcp_toolbox import McpToolEnvironment
from shootout.application.ports import (
    AgentHarness,
    ModelSource,
    NoRunObserver,
    RunObserver,
    ToolEnvironment,
)
from shootout.settings import Settings
from shootout.suite.scripts import SCRIPTS

log = logging.getLogger("shootout")


@dataclass
class Wiring:
    harness_for: Callable[[str], AgentHarness]
    tools: ToolEnvironment
    observer: RunObserver = field(default_factory=NoRunObserver)
    providers: Providers | None = None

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


def wire(settings: Settings, models: ModelSource, fixture_base_url: str) -> Wiring:
    tools: ToolEnvironment = McpToolEnvironment(fixture_base_url)
    endpoint = settings.otel_endpoint
    if not endpoint or not collector_reachable(endpoint):
        if endpoint:
            log.info("telemetry off: no collector at %s", endpoint)
        return Wiring(lambda name: create_harness(name, models), tools)
    providers, instruments = start_otlp(endpoint, "shootout", settings.git_commit)
    log.info("telemetry on: exporting OTLP to %s", endpoint)
    return _traced(models, tools, providers, instruments)


def _traced(
    models: ModelSource, tools: ToolEnvironment, providers: Providers, instruments: Instruments
) -> Wiring:
    traced_models = TracedModelSource(models, instruments)
    return Wiring(
        harness_for=lambda name: TracedHarness(create_harness(name, traced_models), instruments),
        tools=TracedToolEnvironment(tools, instruments),
        observer=OtelRunObserver(instruments),
        providers=providers,
    )
