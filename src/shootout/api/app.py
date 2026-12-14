"""The FastAPI application and its composition root."""

import math
import uuid
from collections.abc import AsyncGenerator
from contextlib import ExitStack, asynccontextmanager
from importlib.metadata import version as package_version
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.sse import EventSourceResponse, ServerSentEvent

from shootout.adapters.harnesses.registry import harness_names
from shootout.adapters.persistence.database import create_engine
from shootout.adapters.persistence.repository import SqlRunRepository
from shootout.adapters.persistence.usage_ledger import SqlUsageLedger
from shootout.adapters.tools.fixture_http import serve_fixtures
from shootout.adapters.tools.mcp_toolbox import FIXTURES
from shootout.api.body_limit import BodySizeLimit
from shootout.api.schemas import (
    RunView,
    StandingView,
    StartRun,
    TaskStandingView,
    TaskView,
)
from shootout.application.ports import ModelSource
from shootout.application.quota import QuotaGate
from shootout.application.run_service import RunService
from shootout.domain.errors import ShootoutError
from shootout.domain.quota import QuotaExceededError, RateLimit, TokenBudget
from shootout.domain.scoring import RunRecord
from shootout.domain.task import Limits
from shootout.settings import Settings
from shootout.suite.tasks import TASKS, get_task
from shootout.wiring import live_events, model_source, wire


def create_app(settings: Settings | None = None, models: ModelSource | None = None) -> FastAPI:
    settings = settings or Settings()
    models = models or model_source(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        engine = create_engine(settings.database_url)
        with ExitStack() as stack:
            base_url = stack.enter_context(serve_fixtures(FIXTURES / "http"))
            wiring = wire(settings, models, base_url)
            stack.callback(wiring.close)
            events = live_events(settings, engine)
            app.state.service = RunService(
                harness_for=wiring.harness_for,
                task_for=get_task,
                tools=wiring.tools,
                runs=SqlRunRepository(engine),
                events=events,
                observer=wiring.observer,
                quota=_quota_gate(settings, SqlUsageLedger(engine)),
            )
            yield
            await events.close()
        await engine.dispose()

    app = FastAPI(title="Shootout", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["content-type"],
    )
    app.add_middleware(BodySizeLimit, max_bytes=settings.max_body_bytes)
    default_limits = Limits(max_turns=settings.max_turns, timeout_s=settings.timeout_s)
    version = package_version("agent-harness-shootout")
    instance = uuid.uuid4().hex
    """Differs per process, so a smoke test can tell that a restart really happened."""

    @app.exception_handler(ShootoutError)
    async def unprocessable(_request: Request, exc: ShootoutError) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=422)

    @app.exception_handler(QuotaExceededError)
    async def too_many_requests(_request: Request, exc: QuotaExceededError) -> JSONResponse:
        retry_after = str(math.ceil(exc.retry_after_s))
        return JSONResponse(
            {"detail": str(exc)}, status_code=429, headers={"Retry-After": retry_after}
        )

    @app.get("/health")
    async def health() -> dict[str, str]:
        """`version` is baked into the image, so a deploy can tell when its release is serving."""
        return {"status": "ok", "instance": instance, "version": version}

    @app.get("/harnesses")
    async def harnesses() -> list[str]:
        return harness_names()

    @app.get("/tasks")
    async def tasks() -> list[TaskView]:
        return [TaskView.of(task) for task in TASKS]

    @app.post("/runs", status_code=202)
    async def start_run(body: StartRun, service: Service, request: Request) -> RunView:
        limits = Limits(
            max_turns=body.max_turns or default_limits.max_turns,
            timeout_s=body.timeout_s or default_limits.timeout_s,
        )
        client = _client_address(request, settings.client_ip_header)
        run = await service.start(body.harness, body.task_id, limits, client, body.model)
        return RunView.of(run)

    @app.get("/runs/{run_id}")
    async def get_run(record: Record) -> RunView:
        return RunView.of(record)

    @app.get("/runs/{run_id}/events", response_class=EventSourceResponse)
    async def run_events(record: Record, service: Service) -> AsyncGenerator[ServerSentEvent]:
        """`started`, one `step` per tool call, `finished`, then `run` with the stored run."""
        if await service.is_live(record.id):
            async for event in service.events(record.id):
                yield ServerSentEvent(event=event.kind.value, data=event.data)
            record = await service.get(record.id) or record
        view = RunView.of(record)
        if view.trajectory is not None and not await service.is_live(record.id):
            # Finished before this process knew it: replay from storage.
            yield ServerSentEvent(event="started", data={"harness": view.harness})
            for step in view.trajectory.steps:
                yield ServerSentEvent(event="step", data=step.model_dump(mode="json"))
            yield ServerSentEvent(event="finished", data={"passed": view.passed})
        yield ServerSentEvent(event="run", data=view.model_dump(mode="json"))

    @app.get("/leaderboard")
    async def get_leaderboard(
        service: Service, by: Literal["harness", "task"] = "harness"
    ) -> list[StandingView] | list[TaskStandingView]:
        """One row per harness, or with `by=task` one row per harness on each task."""
        if by == "task":
            return [TaskStandingView.of_task(row) for row in await service.leaderboard_by_task()]
        return [StandingView.of(standing) for standing in await service.leaderboard()]

    return app


def _quota_gate(settings: Settings, ledger: SqlUsageLedger) -> QuotaGate | None:
    rate = settings.rate_limit_runs
    budget = settings.monthly_token_budget
    if rate is None and budget is None:
        return None
    return QuotaGate(
        ledger,
        rate_limit=RateLimit(rate, settings.rate_limit_window_s) if rate is not None else None,
        budget=TokenBudget(budget) if budget is not None else None,
    )


def _client_address(request: Request, header: str | None) -> str:
    forwarded = request.headers.get(header) if header else None
    if forwarded:
        return forwarded.strip()
    return request.client.host if request.client else "unknown"


def _service(request: Request) -> RunService:
    return request.app.state.service


Service = Annotated[RunService, Depends(_service)]


async def _record(run_id: str, service: Service) -> RunRecord:
    record = await service.get(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"no run {run_id}")
    return record


Record = Annotated[RunRecord, Depends(_record)]
