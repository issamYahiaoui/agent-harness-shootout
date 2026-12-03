"""What the public playground relies on: runs pinned to the scripted model, and a body cap."""

from collections.abc import Iterator

from fastapi.testclient import TestClient

from shootout.api.app import create_app
from shootout.settings import Settings
from tests.e2e.test_api import wait_finished

UNREACHABLE = "http://127.0.0.1:9/v1"
"""A real-model URL nothing listens on: a run that touched it would fail."""


def test_a_scripted_run_never_reaches_the_configured_real_model(database_url: str) -> None:
    settings = Settings(
        database_url=database_url,
        model="openai-compatible",
        model_base_url=UNREACHABLE,
        model_name="real-model",
    )
    with TestClient(create_app(settings)) as api:
        body = {"harness": "baseline", "task_id": "calc-arithmetic", "model": "scripted"}
        run = wait_finished(api, api.post("/runs", json=body).json()["id"])
    assert run["passed"] is True
    assert run["trajectory"]["model"] == "scripted-fake"
    assert run["trajectory"]["usage"]["cost_usd"] == 0


def test_asking_for_a_real_model_the_server_lacks_is_rejected(database_url: str) -> None:
    with TestClient(create_app(Settings(database_url=database_url))) as api:
        body = {"harness": "baseline", "task_id": "calc-arithmetic", "model": "openai-compatible"}
        response = api.post("/runs", json=body)
        assert response.status_code == 422
        assert "model not available: openai-compatible" in response.json()["detail"]
        assert api.post("/runs", json={**body, "model": "gpt"}).status_code == 422


def test_bodies_over_the_cap_get_413(database_url: str) -> None:
    settings = Settings(database_url=database_url, max_body_bytes=256)
    padded = '{"harness": "baseline", "task_id": "calc-arithmetic", "x": "' + "a" * 300 + '"}'

    def chunks() -> Iterator[bytes]:
        yield padded.encode()[:200]
        yield padded.encode()[200:]

    with TestClient(create_app(settings)) as api:
        headers = {"content-type": "application/json"}
        declared = api.post("/runs", content=padded, headers=headers)
        assert declared.status_code == 413
        assert declared.json() == {"detail": "request body too large"}
        streamed = api.post("/runs", content=chunks(), headers=headers)
        assert streamed.status_code == 413
        small = api.post("/runs", json={"harness": "baseline", "task_id": "calc-arithmetic"})
        assert small.status_code == 202
