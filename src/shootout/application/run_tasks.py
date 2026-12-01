"""Use cases: run tasks through a harness and score the answers."""

from collections.abc import Sequence

from shootout.application.ports import AgentHarness, ToolEnvironment
from shootout.domain.scoring import ScoredRun, score
from shootout.domain.task import Limits, Task

__all__ = ["RunTasks", "ScoredRun"]


class RunTasks:
    def __init__(self, harness: AgentHarness, tools: ToolEnvironment, limits: Limits) -> None:
        self._harness = harness
        self._tools = tools
        self._limits = limits

    async def run_one(self, task: Task) -> ScoredRun:
        async with self._tools.open() as toolbox:
            result = await self._harness.run(task, toolbox, self._limits)
        return score(task, result)

    async def run_all(self, tasks: Sequence[Task]) -> list[ScoredRun]:
        """Runs tasks one after another, so timings are not skewed by contention."""
        return [await self.run_one(task) for task in tasks]
