"""Scored runs, stored run records and the leaderboard computed from them."""

import math
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from shootout.domain.task import Task
from shootout.domain.trajectory import RunResult, StopReason


@dataclass(frozen=True, slots=True)
class ScoredRun:
    result: RunResult
    passed: bool


def score(task: Task, result: RunResult) -> ScoredRun:
    """A run passes when it completed and its final answer satisfies the task's checker."""
    passed = result.stop_reason is StopReason.COMPLETED and task.checker.check(result.final_answer)
    return ScoredRun(result=result, passed=passed)


class RunStatus(StrEnum):
    RUNNING = "running"
    FINISHED = "finished"


@dataclass(frozen=True, slots=True)
class RunRecord:
    """A run as stored: started by a caller, finished by the harness."""

    id: str
    harness: str
    task_id: str
    created_at: datetime
    status: RunStatus = RunStatus.RUNNING
    scored: ScoredRun | None = None


@dataclass(frozen=True, slots=True)
class Standing:
    """One harness's row on the leaderboard."""

    harness: str
    runs: int
    passed: int
    p50_ms: int
    p95_ms: int
    mean_input_tokens: float
    mean_output_tokens: float
    mean_steps: float

    @property
    def pass_rate(self) -> float:
        return self.passed / self.runs if self.runs else 0.0


@dataclass(frozen=True, slots=True)
class TaskStanding:
    """One harness's row on one task: where an average across tasks hides a loss."""

    task_id: str
    standing: Standing


def percentile(values: Sequence[int], fraction: float) -> int:
    """Nearest-rank percentile: the smallest value with `fraction` of the values at or below it."""
    if not values:
        return 0
    ordered = sorted(values)
    rank = max(1, math.ceil(fraction * len(ordered)))
    return ordered[rank - 1]


def leaderboard(runs: Iterable[ScoredRun]) -> list[Standing]:
    """Standings per harness, best pass rate first, then lowest median latency."""
    by_harness: dict[str, list[ScoredRun]] = defaultdict(list)
    for run in runs:
        by_harness[run.result.harness].append(run)
    standings = [_standing(name, group) for name, group in by_harness.items()]
    return sorted(standings, key=lambda s: (-s.pass_rate, s.p50_ms, s.harness))


def leaderboard_by_task(runs: Iterable[ScoredRun]) -> list[TaskStanding]:
    """Standings per task and harness: tasks by id, harnesses ranked as on `leaderboard`."""
    by_task: dict[str, list[ScoredRun]] = defaultdict(list)
    for run in runs:
        by_task[run.result.task_id].append(run)
    return [
        TaskStanding(task_id=task_id, standing=standing)
        for task_id in sorted(by_task)
        for standing in leaderboard(by_task[task_id])
    ]


def _standing(harness: str, runs: list[ScoredRun]) -> Standing:
    count = len(runs)
    durations = [run.result.duration_ms for run in runs]
    return Standing(
        harness=harness,
        runs=count,
        passed=sum(run.passed for run in runs),
        p50_ms=percentile(durations, 0.5),
        p95_ms=percentile(durations, 0.95),
        mean_input_tokens=sum(r.result.usage.input_tokens for r in runs) / count,
        mean_output_tokens=sum(r.result.usage.output_tokens for r in runs) / count,
        mean_steps=sum(len(r.result.steps) for r in runs) / count,
    )
