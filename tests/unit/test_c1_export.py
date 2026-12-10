import io
import json
from dataclasses import replace
from typing import Any

import pytest
from pydantic import ValidationError

from shootout.adapters.export.c1 import (
    C1Trajectory,
    c1_json_schema,
    export_c1,
    import_c1,
    write_c1_jsonl,
)
from shootout.domain.trajectory import RunResult, Step, StopReason, Usage
from tests.c1_schema import SCHEMA_FILE, schema_error


def result(run_id: str = "r1") -> RunResult:
    step = Step(0, "calculator", {"expression": "1 + 1"}, 2, None, 3)
    usage = Usage(10, 2)
    return RunResult(
        run_id, "t1", "baseline", "fake", (step,), "2", StopReason.COMPLETED, usage, 15
    )


def failed_tool_run() -> RunResult:
    step = Step(0, "fetch", {"path": "/orders/Z9"}, None, "404 Not Found", 4)
    usage = Usage(5, 1, 2, 0.001)
    return RunResult(
        "r2", "t2", "langgraph", "fake", (step,), "", StopReason.ERROR, usage, 9, "boom"
    )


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


def test_jsonl_writes_one_schema_valid_document_per_line() -> None:
    out = io.StringIO()
    runs = [result("r1"), failed_tool_run(), result("r3")]
    assert write_c1_jsonl(runs, out) == 3
    text = out.getvalue()
    assert text.endswith("\n")
    lines = text.splitlines()
    assert len(lines) == 3
    documents: list[dict[str, Any]] = [json.loads(line) for line in lines]
    assert [schema_error(document) for document in documents] == [None, None, None]
    assert [d["run_id"] for d in documents] == ["r1", "r2", "r3"]
    assert documents[1]["steps"][0]["error"] == "404 Not Found"


def test_jsonl_lines_round_trip_to_the_same_runs() -> None:
    out = io.StringIO()
    runs = [result("r1"), failed_tool_run()]
    write_c1_jsonl(runs, out)
    rebuilt = [
        import_c1(json.loads(line), run.error)
        for line, run in zip(out.getvalue().splitlines(), runs, strict=True)
    ]
    assert rebuilt == runs


def test_jsonl_keeps_non_ascii_text_readable() -> None:
    out = io.StringIO()
    write_c1_jsonl([replace(result(), final_answer="Zürich")], out)
    assert "Zürich" in out.getvalue()


def test_jsonl_of_no_runs_is_empty() -> None:
    out = io.StringIO()
    assert write_c1_jsonl([], out) == 0
    assert out.getvalue() == ""


def test_schema_rejects_a_document_the_exporter_would_never_write() -> None:
    document = export_c1(result()) | {"extra": True}
    assert schema_error(document) is not None
