"""Request and response models of the HTTP API (Pydantic v2)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from shootout.adapters.export.c1 import C1Trajectory, export_c1
from shootout.domain.scoring import RunRecord, Standing, TaskStanding
from shootout.domain.task import Task


class StartRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    harness: str = Field(min_length=1, max_length=64, examples=["baseline"])
    task_id: str = Field(min_length=1, max_length=64, examples=["search-calc-capacity"])
    max_turns: int | None = Field(default=None, ge=1, le=50)
    timeout_s: float | None = Field(default=None, gt=0, le=600)
    model: Literal["scripted", "openai-compatible"] | None = Field(
        default=None,
        description="Run on this model instead of the configured one. `scripted` is always "
        "available and spends no tokens; `openai-compatible` only when the server has one.",
    )


class RunView(BaseModel):
    id: str
    harness: str
    task_id: str
    status: Literal["running", "finished"]
    created_at: datetime
    passed: bool | None
    trajectory: C1Trajectory | None
    error: str | None

    @classmethod
    def of(cls, record: RunRecord) -> "RunView":
        scored = record.scored
        return cls(
            id=record.id,
            harness=record.harness,
            task_id=record.task_id,
            status=record.status.value,
            created_at=record.created_at,
            passed=scored.passed if scored else None,
            trajectory=C1Trajectory.model_validate(export_c1(scored.result)) if scored else None,
            error=scored.result.error if scored else None,
        )


class StandingView(BaseModel):
    harness: str
    runs: int
    passed: int
    pass_rate: float
    p50_ms: int
    p95_ms: int
    mean_input_tokens: float
    mean_output_tokens: float
    mean_steps: float

    @classmethod
    def of(cls, standing: Standing) -> "StandingView":
        return cls(
            harness=standing.harness,
            runs=standing.runs,
            passed=standing.passed,
            pass_rate=round(standing.pass_rate, 4),
            p50_ms=standing.p50_ms,
            p95_ms=standing.p95_ms,
            mean_input_tokens=round(standing.mean_input_tokens, 1),
            mean_output_tokens=round(standing.mean_output_tokens, 1),
            mean_steps=round(standing.mean_steps, 2),
        )


class TaskStandingView(StandingView):
    """A row of `GET /leaderboard?by=task`: one harness on one task."""

    task_id: str

    @classmethod
    def of_task(cls, row: TaskStanding) -> "TaskStandingView":
        return cls(task_id=row.task_id, **StandingView.of(row.standing).model_dump())


class TaskView(BaseModel):
    id: str
    prompt: str
    checker: str
    expected_tools: list[str]

    @classmethod
    def of(cls, task: Task) -> "TaskView":
        return cls(
            id=task.id,
            prompt=task.prompt,
            checker=task.checker.kind,
            expected_tools=list(task.expected_tools),
        )
