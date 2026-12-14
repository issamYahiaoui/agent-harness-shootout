"""End-to-end happy path over HTTP: start a run, stream it, read it, see it on the leaderboard."""

import json
import time
from importlib.metadata import version as package_version
from typing import Any

import pytest
from fastapi.testclient import TestClient

from shootout.api.app import create_app
from shootout.settings import Settings


def client(database_url: str) -> TestClient:
    return TestClient(create_app(Settings(database_url=database_url)))


def sse_events(body: str) -> list[tuple[str, object]]:
    events: list[tuple[str, object]] = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines() if ": " in line)
        if "event" in lines:
            events.append((lines["event"], json.loads(lines["data"])))
    return events


def wait_finished(api: TestClient, run_id: str) -> dict[str, Any]:
    for _ in range(200):
        run = api.get(f"/runs/{run_id}").json()
        if run["status"] == "finished":
            return run
        time.sleep(0.05)
    raise AssertionError("run did not finish")


def test_run_stream_and_leaderboard(database_url: str) -> None:
    with client(database_url) as api:
        assert "baseline" in api.get("/harnesses").json()
        assert len(api.get("/tasks").json()) == 13

        started = api.post("/runs", json={"harness": "baseline", "task_id": "open-orders-audit"})
        assert started.status_code == 202
        run_id = started.json()["id"]

        with api.stream("GET", f"/runs/{run_id}/events") as stream:
            events = sse_events(stream.read().decode())
        kinds = [kind for kind, _ in events]
        assert kinds == ["started", *["step"] * 6, "finished", "run"]
        final = events[-1][1]
        assert isinstance(final, dict)
        assert final["passed"] is True
        assert final["trajectory"]["run_id"] == run_id

        run = wait_finished(api, run_id)
        assert run["trajectory"]["stop_reason"] == "completed"

        board = api.get("/leaderboard").json()
        assert board[0]["harness"] == "baseline"
        assert board[0]["runs"] == 1
        assert board[0]["pass_rate"] == 1.0


def test_leaderboard_by_task(database_url: str) -> None:
    with client(database_url) as api:
        for harness, task in [
            ("baseline", "calc-arithmetic"),
            ("baseline", "open-orders-audit"),
            ("pydantic-ai", "calc-arithmetic"),
        ]:
            run_id = api.post("/runs", json={"harness": harness, "task_id": task}).json()["id"]
            wait_finished(api, run_id)

        response = api.get("/leaderboard", params={"by": "task"})
        assert response.status_code == 200
        rows = response.json()
        # Tasks by id; within a task harnesses rank by pass rate, then latency.
        assert [row["task_id"] for row in rows] == [
            "calc-arithmetic",
            "calc-arithmetic",
            "open-orders-audit",
        ]
        assert {(row["task_id"], row["harness"]) for row in rows} == {
            ("calc-arithmetic", "baseline"),
            ("calc-arithmetic", "pydantic-ai"),
            ("open-orders-audit", "baseline"),
        }
        for row in rows:
            assert (row["runs"], row["pass_rate"]) == (1, 1.0)
            assert row["p50_ms"] >= 0

        by_harness = api.get("/leaderboard", params={"by": "harness"}).json()
        assert by_harness == api.get("/leaderboard").json()
        assert {row["harness"]: row["runs"] for row in by_harness} == {
            "baseline": 2,
            "pydantic-ai": 1,
        }
        assert all("task_id" not in row for row in by_harness)
        assert api.get("/leaderboard", params={"by": "model"}).status_code == 422


def test_finished_runs_replay_from_storage_after_restart(database_url: str) -> None:
    with client(database_url) as api:
        run_id = api.post("/runs", json={"harness": "baseline", "task_id": "calc-arithmetic"})
        run_id = run_id.json()["id"]
        wait_finished(api, run_id)
    # A fresh app knows nothing in memory.
    with client(database_url) as api, api.stream("GET", f"/runs/{run_id}/events") as stream:
        kinds = [kind for kind, _ in sse_events(stream.read().decode())]
    assert kinds == ["started", "step", "finished", "run"]


def test_a_second_replica_streams_a_run_the_first_started(database_url: str) -> None:
    """Two apps on one Postgres database: the run is live on the one that did not start it."""
    if not database_url.startswith("postgresql+psycopg://"):
        pytest.skip("needs SHOOTOUT_TEST_POSTGRES_URL")
    settings = Settings(database_url=database_url, model_delay_s=0.1)
    with TestClient(create_app(settings)) as first, TestClient(create_app(settings)) as second:
        started = first.post("/runs", json={"harness": "baseline", "task_id": "open-orders-audit"})
        run_id = started.json()["id"]
        assert second.get(f"/runs/{run_id}").json()["status"] == "running"
        with second.stream("GET", f"/runs/{run_id}/events") as stream:
            events = sse_events(stream.read().decode())
    kinds = [kind for kind, _ in events]
    assert kinds == ["started", *["step"] * 6, "finished", "run"]
    # Streamed live: a replay from storage would not know the task id at the start.
    assert events[0][1] == {"harness": "baseline", "task_id": "open-orders-audit"}
    final = events[-1][1]
    assert isinstance(final, dict)
    assert final["passed"] is True


def test_rejects_bad_input(database_url: str) -> None:
    with client(database_url) as api:
        assert (
            api.post("/runs", json={"harness": "nope", "task_id": "calc-arithmetic"}).status_code
            == 422
        )
        assert (
            api.post(
                "/runs", json={"harness": "baseline", "task_id": "x", "max_turns": 0}
            ).status_code
            == 422
        )
        assert api.post("/runs", json={"harness": "baseline", "task_id": "nope"}).status_code == 422
        assert api.get("/runs/missing").status_code == 404
        assert api.get("/runs/missing/events").status_code == 404


def test_a_run_survives_a_restart_on_a_plain_postgres_url(database_url: str) -> None:
    """The deployed container gets Neon's URL as is (`postgresql://...`); a restart keeps runs."""
    if not database_url.startswith("postgresql+psycopg://"):
        pytest.skip("needs SHOOTOUT_TEST_POSTGRES_URL")
    plain_url = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    with client(plain_url) as api:
        run_id = api.post("/runs", json={"harness": "baseline", "task_id": "calc-arithmetic"})
        run_id = run_id.json()["id"]
        wait_finished(api, run_id)
        first = api.get("/health").json()["instance"]
    with client(plain_url) as api:
        assert api.get("/health").json()["instance"] != first
        run = api.get(f"/runs/{run_id}").json()
        assert (run["status"], run["passed"]) == ("finished", True)
        assert api.get("/leaderboard").json()[0]["runs"] == 1


def test_health_reports_the_installed_version(database_url: str) -> None:
    """A deploy waits for its own version here before it smoke-tests the API."""
    with client(database_url) as api:
        health = api.get("/health").json()
    assert health["status"] == "ok"
    assert health["version"] == package_version("agent-harness-shootout")
