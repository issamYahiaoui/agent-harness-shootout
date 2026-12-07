"""The harness registry. Adding a harness is one adapter file plus one line here."""

from collections.abc import Callable

from shootout.adapters.harnesses.baseline import BaselineHarness
from shootout.adapters.harnesses.claude_agent_harness import ClaudeAgentHarness
from shootout.adapters.harnesses.langgraph_harness import LangGraphHarness
from shootout.adapters.harnesses.openai_agents_harness import OpenAIAgentsHarness
from shootout.adapters.harnesses.pydantic_ai_harness import PydanticAIHarness
from shootout.application.ports import AgentHarness, ModelSource
from shootout.domain.errors import UnknownHarnessError
from shootout.domain.task import ToolExecution

type HarnessFactory = Callable[[ModelSource, ToolExecution], AgentHarness]

HARNESSES: dict[str, HarnessFactory] = {
    "baseline": BaselineHarness,
    "claude-agent": ClaudeAgentHarness,
    "langgraph": LangGraphHarness,
    "openai-agents": OpenAIAgentsHarness,
    "pydantic-ai": PydanticAIHarness,
}


def harness_names() -> list[str]:
    return sorted(HARNESSES)


def create_harness(
    name: str, models: ModelSource, tool_execution: ToolExecution = ToolExecution.SEQUENTIAL
) -> AgentHarness:
    try:
        factory = HARNESSES[name]
    except KeyError:
        raise UnknownHarnessError(name, harness_names()) from None
    return factory(models, tool_execution)
