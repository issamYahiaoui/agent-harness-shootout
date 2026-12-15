"""Command line: run tasks through harnesses and print a readable report.

This module is the composition root: it wires adapters into the use case and maps
results and errors to terminal output and exit codes. It holds no agent logic.
"""

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from pydantic import ValidationError

from shootout.adapters.events.memory import InMemoryRunEvents
from shootout.adapters.export.c1 import c1_json_schema, export_c1, write_c1_jsonl
from shootout.adapters.harnesses.registry import harness_names
from shootout.adapters.persistence.database import create_engine, upgrade
from shootout.adapters.persistence.repository import SqlRunRepository
from shootout.adapters.tools.fixture_http import serve_fixtures
from shootout.adapters.tools.mcp_toolbox import FIXTURES
from shootout.application.run_service import RunService
from shootout.application.run_tasks import RunTasks, ScoredRun
from shootout.domain.errors import ShootoutError
from shootout.domain.scoring import Standing, leaderboard
from shootout.domain.task import Limits, Task, ToolExecution
from shootout.domain.trajectory import peak_concurrency
from shootout.settings import Settings
from shootout.suite.tasks import TASKS, get_task
from shootout.wiring import Wiring, model_source, wire


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "tasks":
            _print_tasks()
            return 0
        if args.command == "schema":
            print(json.dumps(c1_json_schema(), indent=2))
            return 0
        if args.command == "db":
            upgrade(Settings().database_url)
            print("database is at the latest migration")
            return 0
        if args.command == "serve":
            return _serve(args)
        if args.command == "leaderboard":
            return asyncio.run(_leaderboard(args))
        if args.command == "export":
            return asyncio.run(_export(args))
        return asyncio.run(_run(args))
    except ShootoutError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValidationError as exc:  # configuration from the environment
        print(f"error: invalid configuration: {exc}", file=sys.stderr)
        return 2


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="shootout", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("tasks", help="list the task suite")
    commands.add_parser("schema", help="print the C1 trajectory JSON Schema")
    run = commands.add_parser("run", help="run tasks through one or more harnesses")
    run.add_argument("--harness", default="all", help=f"one of {harness_names()} or 'all'")
    run.add_argument("--task", default="all", help="a task id or 'all'")
    run.add_argument("--max-turns", type=int, default=Limits().max_turns)
    run.add_argument("--timeout", type=float, default=Limits().timeout_s, help="seconds per run")
    run.add_argument("--out", type=Path, help="write each run as a C1 trajectory JSON file here")
    run.add_argument("--store", action="store_true", help="also save runs to the database")
    run.add_argument(
        "--parallel-tools",
        action="store_true",
        help="let harnesses run the tool calls of one turn concurrently, as their SDK does "
        "by default (default: one at a time, in the model's order)",
    )
    db = commands.add_parser("db", help="database commands")
    db.add_argument("action", choices=["upgrade"], help="apply all migrations")
    serve = commands.add_parser("serve", help="run the HTTP API")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--migrate", action="store_true", help="apply migrations first")
    board = commands.add_parser("leaderboard", help="rebuild the leaderboard from stored runs")
    board.add_argument("--json", type=Path, help="also write it as JSON here")
    export = commands.add_parser("export", help="export stored runs as trajectories")
    export.add_argument(
        "--format",
        choices=["c1-jsonl"],
        required=True,
        help="c1-jsonl: one C1 trajectory per line (JSON Lines)",
    )
    export.add_argument("--out", type=Path, help="write to this file (default: standard output)")
    export.add_argument("--harness", help="only runs of this harness")
    export.add_argument("--task", help="only runs of this task id")
    return parser


async def _run(args: argparse.Namespace) -> int:
    names = harness_names() if args.harness == "all" else [args.harness]
    tasks = list(TASKS) if args.task == "all" else [get_task(args.task)]
    limits = Limits(max_turns=args.max_turns, timeout_s=args.timeout)
    settings = Settings()
    with serve_fixtures(FIXTURES / "http") as base_url:
        execution = ToolExecution.PARALLEL if args.parallel_tools else ToolExecution.SEQUENTIAL
        wiring = wire(settings, model_source(settings), base_url, execution)
        try:
            if args.store:
                runs = await _run_and_store(settings, wiring, names, tasks, limits)
            else:
                runs: list[ScoredRun] = []
                for name in names:
                    harness = wiring.harness_for(name)
                    use_case = RunTasks(harness, wiring.tools, limits, wiring.observer)
                    runs.extend(await use_case.run_all(tasks))
        finally:
            wiring.close()
    _print_report(runs)
    if args.out:
        _write_trajectories(args.out, runs)
    return 0 if all(run.passed for run in runs) else 1


async def _run_and_store(
    settings: Settings,
    wiring: Wiring,
    names: Sequence[str],
    tasks: Sequence[Task],
    limits: Limits,
) -> list[ScoredRun]:
    engine = create_engine(settings.database_url)
    service = RunService(
        harness_for=wiring.harness_for,
        task_for=get_task,
        tools=wiring.tools,
        runs=SqlRunRepository(engine),
        events=InMemoryRunEvents(),
        observer=wiring.observer,
    )
    try:
        return [await service.execute(name, task.id, limits) for name in names for task in tasks]
    finally:
        await engine.dispose()


async def _leaderboard(args: argparse.Namespace) -> int:
    engine = create_engine(Settings().database_url)
    try:
        standings = leaderboard(await SqlRunRepository(engine).finished())
    finally:
        await engine.dispose()
    _print_leaderboard(standings)
    if args.json:
        rows = [{**asdict(s), "pass_rate": round(s.pass_rate, 4)} for s in standings]
        args.json.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    return 0


async def _export(args: argparse.Namespace) -> int:
    engine = create_engine(Settings().database_url)
    try:
        stored = await SqlRunRepository(engine).finished()
    finally:
        await engine.dispose()
    results = [
        run.result
        for run in stored
        if args.harness in (None, run.result.harness) and args.task in (None, run.result.task_id)
    ]
    if args.out is None:
        write_c1_jsonl(results, sys.stdout)
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as out:
        count = write_c1_jsonl(results, out)
    print(f"wrote {count} trajectories to {args.out}", file=sys.stderr)
    return 0


def _print_leaderboard(standings: Sequence[Standing]) -> None:
    header = f"{'harness':<14} {'runs':>5} {'pass':>6} {'p50 ms':>7} {'p95 ms':>7} "
    header += f"{'tokens in/out':>14} {'steps':>6}"
    print(header)
    print("-" * len(header))
    for s in standings:
        tokens = f"{s.mean_input_tokens:.0f}/{s.mean_output_tokens:.0f}"
        print(
            f"{s.harness:<14} {s.runs:>5} {s.pass_rate:>6.0%} {s.p50_ms:>7} {s.p95_ms:>7} "
            f"{tokens:>14} {s.mean_steps:>6.1f}"
        )
    if not standings:
        print("no stored runs yet: run `shootout run --store` or start runs through the API")


def _serve(args: argparse.Namespace) -> int:
    import uvicorn

    from shootout.adapters.telemetry.logs import configure_json_logging
    from shootout.api.app import create_app

    configure_json_logging()
    if args.migrate:
        upgrade(Settings().database_url)
    uvicorn.run(create_app(), host=args.host, port=args.port, log_config=None)
    return 0


def _print_tasks() -> None:
    for task in TASKS:
        print(f"{task.id:<26} {len(task.expected_tools)} tool call(s)  {task.checker.kind}")


def _print_report(runs: Sequence[ScoredRun]) -> None:
    header = f"{'harness':<12} {'task':<26} {'result':<6} {'stop':<11} {'steps':>5} "
    header += f"{'overlap':>7} {'trimmed':>7} {'tokens in/out':>14} {'ms':>6}"
    print(header)
    print("-" * len(header))
    for run in runs:
        r = run.result
        tokens = f"{r.usage.input_tokens}/{r.usage.output_tokens}"
        print(
            f"{r.harness:<12} {r.task_id:<26} {'pass' if run.passed else 'FAIL':<6} "
            f"{r.stop_reason.value:<11} {len(r.steps):>5} {peak_concurrency(r.steps):>7} "
            f"{r.trimmed_exchanges:>7} {tokens:>14} {r.duration_ms:>6}"
        )
    passed = sum(run.passed for run in runs)
    print("\noverlap: the most tool calls that ran at the same time in the run")
    print("trimmed: old tool exchanges left out of model requests to fit the context budget")
    print(f"{passed}/{len(runs)} passed")


def _write_trajectories(directory: Path, runs: Sequence[ScoredRun]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for run in runs:
        path = directory / f"{run.result.harness}-{run.result.task_id}.json"
        path.write_text(json.dumps(export_c1(run.result), indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(runs)} trajectories to {directory}")


if __name__ == "__main__":
    raise SystemExit(main())
