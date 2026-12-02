"""Quotas over HTTP: `POST /runs` answers 429 with Retry-After past the rate limit or the
monthly token budget, both kept in the database."""

from fastapi.testclient import TestClient

from shootout.api.app import create_app
from shootout.settings import Settings
from tests.e2e.test_api import wait_finished

RUN = {"harness": "baseline", "task_id": "calc-arithmetic"}


def test_rate_limit_is_per_client_address(database_url: str) -> None:
    settings = Settings(
        database_url=database_url, rate_limit_runs=2, client_ip_header="cf-connecting-ip"
    )
    alice = {"cf-connecting-ip": "203.0.113.7"}
    with TestClient(create_app(settings)) as api:
        for _ in range(2):
            assert api.post("/runs", json=RUN, headers=alice).status_code == 202
        refused = api.post("/runs", json=RUN, headers=alice)
        assert refused.status_code == 429
        assert "rate limit" in refused.json()["detail"]
        assert 3500 <= int(refused.headers["retry-after"]) <= 3600
        other = api.post("/runs", json=RUN, headers={"cf-connecting-ip": "198.51.100.2"})
        assert other.status_code == 202
    # The count is stored, not held in memory: a restarted app still refuses.
    with TestClient(create_app(settings)) as api:
        assert api.post("/runs", json=RUN, headers=alice).status_code == 429


def test_monthly_budget_refuses_runs_once_spent(database_url: str) -> None:
    settings = Settings(database_url=database_url, monthly_token_budget=1)
    with TestClient(create_app(settings)) as api:
        first = api.post("/runs", json=RUN)
        assert first.status_code == 202
        run = wait_finished(api, first.json()["id"])
        assert run["trajectory"]["usage"]["input_tokens"] > 0
        refused = api.post("/runs", json=RUN)
        assert refused.status_code == 429
        assert "budget" in refused.json()["detail"]
        assert int(refused.headers["retry-after"]) > 0


def test_bad_input_is_rejected_before_it_counts(database_url: str) -> None:
    settings = Settings(database_url=database_url, rate_limit_runs=1)
    with TestClient(create_app(settings)) as api:
        assert api.post("/runs", json={**RUN, "harness": "nope"}).status_code == 422
        assert api.post("/runs", json=RUN).status_code == 202
        assert api.post("/runs", json=RUN).status_code == 429
