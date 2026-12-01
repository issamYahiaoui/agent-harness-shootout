import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from shootout.adapters.export.c1 import C1Trajectory, c1_json_schema, export_c1, import_c1
from shootout.domain.trajectory import RunResult, Step, StopReason, Usage

SCHEMA_FILE = Path(__file__).resolve().parents[2] / "schemas" / "trajectory.v1.json"


def result() -> RunResult:
    step = Step(0, "calculator", {"expression": "1 + 1"}, 2, None, 3)
    usage = Usage(10, 2)
    return RunResult("r1", "t1", "baseline", "fake", (step,), "2", StopReason.COMPLETED, usage, 15)


def test_export_validates_and_round_trips() -> None:
    document = export_c1(result())
    assert document["steps"][0]["result"] == 2
    assert C1Trajectory.model_validate(document).stop_reason == "completed"


def test_rejects_unknown_stop_reason() -> None:
    document = result().to_c1() | {"stop_reason": "gave_up"}
    with pytest.raises(ValidationError):
        C1Trajectory.model_validate(document)


def test_committed_schema_is_current() -> None:
    """Regenerate with: uv run shootout schema > schemas/trajectory.v1.json"""
    assert json.loads(SCHEMA_FILE.read_text(encoding="utf-8")) == c1_json_schema()


def test_import_rebuilds_the_run_result() -> None:
    original = result()
    assert import_c1(export_c1(original), original.error) == original
