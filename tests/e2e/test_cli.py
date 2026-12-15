"""End-to-end happy path: the CLI runs the whole suite and writes trajectories."""

import json
from pathlib import Path

import pytest

from shootout.cli import main
from shootout.suite.scripts import SCRIPTS
from tests.c1_schema import schema_error
from tests.openai_fake import ScriptedCompletions, serve


def test_runs_the_suite_and_writes_c1_trajectories(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["run", "--harness", "baseline", "--out", str(tmp_path)]) == 0
    report = capsys.readouterr().out
    assert "14/14 passed" in report
    files = sorted(tmp_path.glob("*.json"))
    assert len(files) == 14
    document = json.loads((tmp_path / "baseline-open-orders-audit.json").read_text())
    assert document["stop_reason"] == "completed"
    assert len(document["steps"]) == 6


def test_parallel_tools_runs_every_harness_through_the_suite(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["run", "--parallel-tools", "--task", "open-orders-audit"]) == 0
    report = capsys.readouterr().out
    assert "5/5 passed" in report
    assert "overlap" in report


def test_report_shows_which_harness_trimmed_the_context(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["run", "--task", "long-manifest-audit"]) == 0
    rows = {
        line.split()[0]: line.split()
        for line in capsys.readouterr().out.splitlines()
        if "long-manifest-audit" in line
    }
    trimmed_column = 6  # harness task result stop steps overlap trimmed ...
    assert rows["baseline"][trimmed_column] == "2"
    assert {row[trimmed_column] for name, row in rows.items() if name != "baseline"} == {"0"}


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


def test_exports_stored_runs_as_c1_json_lines(
    database_url: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("SHOOTOUT_DATABASE_URL", database_url)
    for harness in ("baseline", "pydantic-ai"):
        args = ["run", "--harness", harness, "--task", "calc-arithmetic", "--store"]
        assert main(args) == 0
    assert main(["run", "--harness", "baseline", "--task", "search-founder", "--store"]) == 0
    capsys.readouterr()

    out = tmp_path / "exports" / "runs.jsonl"
    assert main(["export", "--format", "c1-jsonl", "--out", str(out)]) == 0
    assert "wrote 3 trajectories" in capsys.readouterr().err
    lines = out.read_text(encoding="utf-8").splitlines()
    documents = [json.loads(line) for line in lines]
    assert all(schema_error(document) is None for document in documents)
    assert sorted(d["harness"] for d in documents) == ["baseline", "baseline", "pydantic-ai"]

    assert main(["export", "--format", "c1-jsonl", "--harness", "baseline"]) == 0
    baseline = capsys.readouterr().out.splitlines()
    assert {json.loads(line)["task_id"] for line in baseline} == {
        "calc-arithmetic",
        "search-founder",
    }
    assert main(["export", "--format", "c1-jsonl", "--task", "search-founder"]) == 0
    assert len(capsys.readouterr().out.splitlines()) == 1


def test_export_needs_a_known_format(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["export", "--format", "csv"])
    assert exit_info.value.code == 2
    assert "invalid choice" in capsys.readouterr().err


def test_runs_against_an_openai_compatible_provider(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    with serve(ScriptedCompletions(SCRIPTS)) as fake:
        monkeypatch.setenv("SHOOTOUT_MODEL", "openai-compatible")
        monkeypatch.setenv("SHOOTOUT_MODEL_BASE_URL", fake.base_url)
        monkeypatch.setenv("SHOOTOUT_MODEL_API_KEY", "sk-test")
        monkeypatch.setenv("SHOOTOUT_MODEL_NAME", "fake-gpt")
        code = main(
            ["run", "--harness", "baseline", "--task", "search-founder", "--out", str(tmp_path)]
        )
    assert code == 0
    assert "1/1 passed" in capsys.readouterr().out
    assert fake.requests[0].headers["authorization"] == "Bearer sk-test"
    document = json.loads((tmp_path / "baseline-search-founder.json").read_text())
    assert document["model"] == "fake-gpt"


def test_incomplete_provider_config_exits_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SHOOTOUT_MODEL", "openai-compatible")
    assert main(["run", "--task", "search-founder"]) == 2
    assert "SHOOTOUT_MODEL_BASE_URL" in capsys.readouterr().err
