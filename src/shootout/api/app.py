"""The FastAPI application and its composition root."""

from collections.abc import AsyncGenerator
from contextlib import ExitStack, asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.sse import EventSourceResponse, ServerSentEvent

from shootout.adapters.harnesses.registry import harness_names
from shootout.adapters.models.scripted import ScriptedModelSource
from shootout.adapters.persistence.database import create_engine
from shootout.adapters.persistence.repository import SqlRunRepository
from shootout.adapters.tools.fixture_http import serve_fixtures
from shootout.adapters.tools.mcp_toolbox import FIXTURES
from shootout.api.schemas import RunView, StandingView, StartRun, TaskView
from shootout.application.events import RunEvents
from shootout.application.ports import ModelSource
from shootout.application.run_service import RunService
from shootout.domain.errors import ShootoutError
from shootout.domain.scoring import RunRecord
from shootout.domain.task import Limits
from shootout.settings import Settings
from shootout.suite.scripts import SCRIPTS
from shootout.suite.tasks import TASKS, get_task
from shootout.wiring import wire


def create_app(settings: Settings | None = None, models: ModelSource | None = None) -> FastAPI:
    settings = settings or Settings()
    models = models or ScriptedModelSource(SCRIPTS, delay_s=settings.model_delay_s)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        engine = create_engine(settings.database_url)
        with ExitStack() as stack:
            base_url = stack.enter_context(serve_fixtures(FIXTURES / "http"))
            wiring = wire(settings, models, base_url)
            stack.callback(wiring.close)
            app.state.service = RunService(
                harness_for=wiring.harness_for,
                task_for=get_task,
                tools=wiring.tools,
                runs=SqlRunRepository(engine),
                events=RunEvents(),
                observer=wiring.observer,
            )
            yield
        await engine.dispose()

    app = FastAPI(title="Shootout", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["content-type"],
    )
    default_limits = Limits(max_turns=settings.max_turns, timeout_s=settings.timeout_s)

    @app.exception_handler(ShootoutError)
    async def unprocessable(_request: Request, exc: ShootoutError) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=422)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/harnesses")
    async def harnesses() -> list[str]:
        return harness_names()

    @app.get("/tasks")
    async def tasks() -> list[TaskView]:
        return [TaskView.of(task) for task in TASKS]

    @app.post("/runs", status_code=202)
    async def start_run(body: StartRun, service: Service) -> RunView:
        limits = Limits(
            max_turns=body.max_turns or default_limits.max_turns,
            timeout_s=body.timeout_s or default_limits.timeout_s,
        )
        return RunView.of(await service.start(body.harness, body.task_id, limits))

    @app.get("/runs/{run_id}")
    async def get_run(record: Record) -> RunView:
        return RunView.of(record)

    @app.get("/runs/{run_id}/events", response_class=EventSourceResponse)
    async def run_events(record: Record, service: Service) -> AsyncGenerator[ServerSentEvent]:
        """`started`, one `step` per tool call, `finished`, then `run` with the stored run."""
        if service.is_live(record.id):
            async for event in service.events(record.id):
                yield ServerSentEvent(event=event.kind.value, data=event.data)
            record = await service.get(record.id) or record
        view = RunView.of(record)
        if view.trajectory is not None and not service.is_live(record.id):
            # Finished before this process knew it: replay from storage.
            yield ServerSentEvent(event="started", data={"harness": view.harness})
            for step in view.trajectory.steps:
                yield ServerSentEvent(event="step", data=step.model_dump(mode="json"))
            yield ServerSentEvent(event="finished", data={"passed": view.passed})
        yield ServerSentEvent(event="run", data=view.model_dump(mode="json"))

    @app.get("/leaderboard")
    async def get_leaderboard(service: Service) -> list[StandingView]:
        return [StandingView.of(standing) for standing in await service.leaderboard()]

    return app


def _service(request: Request) -> RunService:
    return request.app.state.service


Service = Annotated[RunService, Depends(_service)]


async def _record(run_id: str, service: Service) -> RunRecord:
    record = await service.get(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"no run {run_id}")
    return record


Record = Annotated[RunRecord, Depends(_record)]
