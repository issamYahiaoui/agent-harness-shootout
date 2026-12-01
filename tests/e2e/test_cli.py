"""End-to-end happy path: the CLI runs the whole suite and writes trajectories."""

import json
from pathlib import Path

import pytest

from shootout.cli import main


def test_runs_the_suite_and_writes_c1_trajectories(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["run", "--harness", "baseline", "--out", str(tmp_path)]) == 0
    report = capsys.readouterr().out
    assert "10/10 passed" in report
    files = sorted(tmp_path.glob("*.json"))
    assert len(files) == 10
    document = json.loads((tmp_path / "baseline-open-orders-audit.json").read_text())
    assert document["stop_reason"] == "completed"
    assert len(document["steps"]) == 6


def test_reports_failures_with_exit_code(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["run", "--task", "open-orders-audit", "--max-turns", "2"]) == 1
    assert "step_limit" in capsys.readouterr().out


def test_unknown_names_exit_2(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["run", "--harness", "nope"]) == 2
    assert "unknown harness" in capsys.readouterr().err
    assert main(["tasks"]) == 0


def test_leaderboard_regenerates_from_stored_runs(
    database_url: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("SHOOTOUT_DATABASE_URL", database_url)
    assert main(["run", "--harness", "baseline", "--task", "calc-arithmetic", "--store"]) == 0
    assert main(["run", "--harness", "langgraph", "--task", "calc-arithmetic", "--store"]) == 0
    capsys.readouterr()
    board = tmp_path / "leaderboard.json"
    assert main(["leaderboard", "--json", str(board)]) == 0
    assert "baseline" in capsys.readouterr().out
    rows = json.loads(board.read_text())
    assert sorted(row["harness"] for row in rows) == ["baseline", "langgraph"]
    assert all(row["runs"] == 1 and row["pass_rate"] == 1.0 for row in rows)
