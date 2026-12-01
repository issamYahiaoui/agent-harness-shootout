"""The harness registry. Adding a harness is one adapter file plus one line here."""

from collections.abc import Callable

from shootout.adapters.harnesses.baseline import BaselineHarness
from shootout.application.ports import AgentHarness, ModelSource
from shootout.domain.errors import UnknownHarnessError

type HarnessFactory = Callable[[ModelSource], AgentHarness]

HARNESSES: dict[str, HarnessFactory] = {
    "baseline": BaselineHarness,
}


def harness_names() -> list[str]:
    return sorted(HARNESSES)


def create_harness(name: str, models: ModelSource) -> AgentHarness:
    try:
        factory = HARNESSES[name]
    except KeyError:
        raise UnknownHarnessError(name, harness_names()) from None
    return factory(models)
