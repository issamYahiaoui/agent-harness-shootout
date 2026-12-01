"""Command line: run tasks through harnesses and print a readable report.

This module is the composition root: it wires adapters into the use case and maps
results and errors to terminal output and exit codes. It holds no agent logic.
"""

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from shootout.adapters.export.c1 import c1_json_schema, export_c1
from shootout.adapters.harnesses.registry import create_harness, harness_names
from shootout.adapters.models.scripted import ScriptedModelSource
from shootout.adapters.tools.fixture_http import serve_fixtures
from shootout.adapters.tools.mcp_toolbox import FIXTURES, McpToolEnvironment
from shootout.application.run_tasks import RunTasks, ScoredRun
from shootout.domain.errors import ShootoutError
from shootout.domain.task import Limits
from shootout.suite.scripts import SCRIPTS
from shootout.suite.tasks import TASKS, get_task


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "tasks":
            _print_tasks()
            return 0
        if args.command == "schema":
            print(json.dumps(c1_json_schema(), indent=2))
            return 0
        return asyncio.run(_run(args))
    except ShootoutError as exc:
        print(f"error: {exc}", file=sys.stderr)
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
    return parser


async def _run(args: argparse.Namespace) -> int:
    names = harness_names() if args.harness == "all" else [args.harness]
    tasks = list(TASKS) if args.task == "all" else [get_task(args.task)]
    limits = Limits(max_turns=args.max_turns, timeout_s=args.timeout)
    models = ScriptedModelSource(SCRIPTS)
    with serve_fixtures(FIXTURES / "http") as base_url:
        tools = McpToolEnvironment(base_url)
        runs: list[ScoredRun] = []
        for name in names:
            use_case = RunTasks(create_harness(name, models), tools, limits)
            runs.extend(await use_case.run_all(tasks))
    _print_report(runs)
    if args.out:
        _write_trajectories(args.out, runs)
    return 0 if all(run.passed for run in runs) else 1


def _print_tasks() -> None:
    for task in TASKS:
        print(f"{task.id:<26} {len(task.expected_tools)} tool call(s)  {task.checker.kind}")


def _print_report(runs: Sequence[ScoredRun]) -> None:
    header = f"{'harness':<12} {'task':<26} {'result':<6} {'stop':<11} {'steps':>5} "
    header += f"{'tokens in/out':>14} {'ms':>6}"
    print(header)
    print("-" * len(header))
    for run in runs:
        r = run.result
        tokens = f"{r.usage.input_tokens}/{r.usage.output_tokens}"
        print(
            f"{r.harness:<12} {r.task_id:<26} {'pass' if run.passed else 'FAIL':<6} "
            f"{r.stop_reason.value:<11} {len(r.steps):>5} {tokens:>14} {r.duration_ms:>6}"
        )
    passed = sum(run.passed for run in runs)
    print(f"\n{passed}/{len(runs)} passed")


def _write_trajectories(directory: Path, runs: Sequence[ScoredRun]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for run in runs:
        path = directory / f"{run.result.harness}-{run.result.task_id}.json"
        path.write_text(json.dumps(export_c1(run.result), indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(runs)} trajectories to {directory}")


if __name__ == "__main__":
    raise SystemExit(main())
