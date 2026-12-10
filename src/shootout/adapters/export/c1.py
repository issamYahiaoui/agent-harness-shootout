"""Contract C1, the trajectory document, as a Pydantic model.

`RunResult.to_c1()` builds the document; this model validates it at the boundary before it
leaves the process (files, API responses) and publishes the JSON Schema in `schemas/`.
"""

import json
from collections.abc import Iterable
from typing import Any, Literal, TextIO

from pydantic import BaseModel, ConfigDict, Field

from shootout.domain.trajectory import JsonValue, RunResult, Step, StopReason, Usage


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class C1Step(_Strict):
    index: int = Field(ge=0)
    type: Literal["tool_call"]
    name: str
    arguments: dict[str, JsonValue]
    result: JsonValue
    error: str | None
    duration_ms: int = Field(ge=0)


class C1Usage(_Strict):
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    cached_tokens: int = Field(ge=0)
    cost_usd: float = Field(ge=0)


class C1Trajectory(_Strict):
    """A run's trajectory, schema version 1."""

    schema_version: Literal["1"]
    run_id: str
    task_id: str
    harness: str
    model: str
    steps: list[C1Step]
    final_answer: str
    stop_reason: Literal["completed", "step_limit", "timeout", "error"]
    usage: C1Usage
    duration_ms: int = Field(ge=0)


def export_c1(result: RunResult) -> dict[str, Any]:
    """The validated C1 document for one run."""
    return C1Trajectory.model_validate(result.to_c1()).model_dump(mode="json")


def write_c1_jsonl(results: Iterable[RunResult], out: TextIO) -> int:
    """Write each run as one validated C1 document per line (JSON Lines); return the count.

    Trajectory tools that read C1 JSON Lines, such as `agent-trajectory-evals`, load the file
    as written.
    """
    count = 0
    for result in results:
        out.write(json.dumps(export_c1(result), ensure_ascii=False, separators=(",", ":")) + "\n")
        count += 1
    return count


def c1_json_schema() -> dict[str, Any]:
    return C1Trajectory.model_json_schema()


def import_c1(document: Any, error: str | None = None) -> RunResult:
    """Rebuild a run result from a stored C1 document (validated first)."""
    doc = C1Trajectory.model_validate(document)
    return RunResult(
        run_id=doc.run_id,
        task_id=doc.task_id,
        harness=doc.harness,
        model=doc.model,
        steps=tuple(
            Step(s.index, s.name, s.arguments, s.result, s.error, s.duration_ms) for s in doc.steps
        ),
        final_answer=doc.final_answer,
        stop_reason=StopReason(doc.stop_reason),
        usage=Usage(
            doc.usage.input_tokens,
            doc.usage.output_tokens,
            doc.usage.cached_tokens,
            doc.usage.cost_usd,
        ),
        duration_ms=doc.duration_ms,
        error=error,
    )
