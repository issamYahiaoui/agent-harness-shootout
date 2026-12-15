"""Generate the README's "By the numbers" table. Never type a number by hand.

    uv run python scripts/by_the_numbers.py stats [--image-size-bytes N]   # size, tests, deps, build
    uv run python scripts/by_the_numbers.py bench                          # headline performance
    uv run python scripts/by_the_numbers.py render                         # write both into README.md
    uv run python scripts/by_the_numbers.py check                          # CI: fail if README is stale

`stats` and `bench` write JSON beside the table (docs/numbers/); `render` only formats those
files, so the README always matches the committed results. `check` also recomputes the
deterministic numbers (lines of code, test count, dependency count) and fails if the committed
results no longer describe the code.
"""

import argparse
import asyncio
import json
import platform
import re
import shutil
import statistics
import subprocess
import sys
import time
import tomllib
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from shootout.domain.scoring import percentile

ROOT = Path(__file__).resolve().parents[1]
NUMBERS = ROOT / "docs" / "numbers"
STATS_FILE = NUMBERS / "stats.json"
BENCH_FILE = NUMBERS / "bench.json"
README = ROOT / "README.md"
START, END = "<!-- NUMBERS:START -->", "<!-- NUMBERS:END -->"

WARMUP_PASSES = 1
MEASURED_PASSES = 3  # 3 passes over the 14 tasks: 42 measured runs per harness
FAKE_DELAY_S = 0.02  # fixed delay per model turn, so provider time is known and constant
TOOL_DELAY_S = 0.02  # fixed delay per tool call, so running calls together is visible


def git_commit() -> str:
    out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    return out.stdout.strip() or "unknown"


def machine() -> str:
    cpus = subprocess.run(["nproc"], capture_output=True, text=True).stdout.strip() or "?"
    return (
        f"{platform.system()} {platform.machine()}, {cpus} CPU, Python {platform.python_version()}"
    )


def scc(paths: list[str], exclude: str | None = None) -> dict[str, int]:
    """Code lines (no blanks or comments) per language, from scc."""
    binary = shutil.which("scc") or str(Path.home() / "go" / "bin" / "scc")
    command = [binary, "--format", "json", "--no-cocomo"]
    if exclude:
        command += ["--exclude-dir", exclude]
    result = subprocess.run(
        [*command, *paths], cwd=ROOT, capture_output=True, text=True, check=True
    )
    return {row["Name"]: row["Code"] for row in json.loads(result.stdout) if row["Code"]}


def deterministic() -> dict[str, Any]:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    web = json.loads((ROOT / "web" / "package.json").read_text(encoding="utf-8"))
    collected = subprocess.run(
        ["uv", "run", "pytest", "--collect-only", "-q"], cwd=ROOT, capture_output=True, text=True
    ).stdout
    match = re.search(r"(\d+) tests? collected", collected)
    return {
        "python_source": scc(["src"]),
        "python_tests": scc(["tests"]),
        "web_source": scc(["web/app", "web/components", "web/lib"]),
        "baseline_loop_lines": scc(["src/shootout/adapters/harnesses/baseline.py"]).get(
            "Python", 0
        ),
        "python_runtime_dependencies": len(pyproject["project"]["dependencies"]),
        "web_runtime_dependencies": len(web.get("dependencies", {})),
        "tests": int(match.group(1)) if match else 0,
    }


def measure_tests() -> dict[str, Any]:
    report = ROOT / ".pytest-report.xml"
    coverage = ROOT / "coverage.json"
    started = time.monotonic()
    subprocess.run(
        [
            "uv",
            "run",
            "pytest",
            "-q",
            "--cov=shootout",
            "--cov-report=json",
            f"--junitxml={report}",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    wall = time.monotonic() - started
    suite = ET.parse(report).getroot()
    suite = suite if suite.tag == "testsuite" else suite[0]
    percent = json.loads(coverage.read_text())["totals"]["percent_covered"]
    report.unlink()
    coverage.unlink()
    return {"passed": int(suite.get("tests", 0)) - int(suite.get("failures", 0)),
            "coverage_percent": round(percent, 1), "wall_s": round(wall, 1)}  # fmt: skip


def cmd_stats(args: argparse.Namespace) -> None:
    previous = json.loads(STATS_FILE.read_text()) if STATS_FILE.exists() else {}
    stats = {
        **deterministic(),
        "test_run": measure_tests(),
        "image_size_bytes": args.image_size_bytes or previous.get("image_size_bytes"),
        "commit": git_commit(),
        "date": datetime.now(UTC).date().isoformat(),
        "machine": machine(),
    }
    NUMBERS.mkdir(parents=True, exist_ok=True)
    STATS_FILE.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {STATS_FILE.relative_to(ROOT)}")


async def run_bench() -> dict[str, dict[str, list[dict[str, Any]]]]:
    """Raw runs per tool execution mode, then per harness."""
    from shootout.adapters.harnesses.registry import create_harness, harness_names
    from shootout.adapters.models.scripted import ScriptedModelSource
    from shootout.adapters.tools.delayed import DelayedToolEnvironment
    from shootout.adapters.tools.fixture_http import serve_fixtures
    from shootout.adapters.tools.mcp_toolbox import FIXTURES, McpToolEnvironment
    from shootout.application.run_tasks import RunTasks
    from shootout.domain.task import Limits, ToolExecution
    from shootout.domain.trajectory import peak_concurrency
    from shootout.suite.scripts import SCRIPTS
    from shootout.suite.tasks import TASKS

    models = ScriptedModelSource(SCRIPTS, delay_s=FAKE_DELAY_S)
    raw: dict[str, dict[str, list[dict[str, Any]]]] = {}
    with serve_fixtures(FIXTURES / "http") as base_url:
        tools = DelayedToolEnvironment(McpToolEnvironment(base_url), TOOL_DELAY_S)
        for mode in ToolExecution:
            raw[mode.value] = {}
            for name in harness_names():
                use_case = RunTasks(create_harness(name, models, mode), tools, Limits())
                for _ in range(WARMUP_PASSES):
                    await use_case.run_all(TASKS)
                runs = []
                for _ in range(MEASURED_PASSES):
                    runs += await use_case.run_all(TASKS)
                raw[mode.value][name] = [
                    {"task": r.result.task_id, "passed": r.passed,
                     "duration_ms": r.result.duration_ms,
                     "input_tokens": r.result.usage.input_tokens,
                     "output_tokens": r.result.usage.output_tokens, "steps": len(r.result.steps),
                     "step_starts_ms": [s.started_ms for s in r.result.steps],
                     "trimmed_exchanges": r.result.trimmed_exchanges,
                     "peak_tool_concurrency": peak_concurrency(r.result.steps)}
                    for r in runs
                ]  # fmt: skip
    return raw


def summarise(raw: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """One row per harness for one tool execution mode; overhead is against its baseline."""
    baseline_median = {
        task: statistics.median(r["duration_ms"] for r in raw["baseline"] if r["task"] == task)
        for task in {r["task"] for r in raw["baseline"]}
    }
    rows = []
    for name, runs in raw.items():
        durations = [r["duration_ms"] for r in runs]
        overheads = [round(r["duration_ms"] - baseline_median[r["task"]]) for r in runs]
        rows.append(
            {
                "harness": name,
                "runs": len(runs),
                "success_rate": sum(r["passed"] for r in runs) / len(runs),
                "p50_ms": percentile(durations, 0.5),
                "p95_ms": percentile(durations, 0.95),
                "overhead_p50_ms": percentile(overheads, 0.5),
                "overhead_p95_ms": percentile(overheads, 0.95),
                "mean_input_tokens": round(statistics.mean(r["input_tokens"] for r in runs)),
                "mean_output_tokens": round(statistics.mean(r["output_tokens"] for r in runs)),
                "peak_tool_concurrency": max(r["peak_tool_concurrency"] for r in runs),
            }
        )
    return sorted(rows, key=lambda row: row["p50_ms"])


def parallel_gain(
    sequential: dict[str, list[dict[str, Any]]], parallel: dict[str, list[dict[str, Any]]]
) -> list[dict[str, Any]]:
    """Per harness: median run time on the tasks with several calls in one turn, both modes."""
    multi = {
        r["task"] for runs in parallel.values() for r in runs if r["peak_tool_concurrency"] > 1
    }
    rows = []
    for name in sequential:
        before = statistics.median(r["duration_ms"] for r in sequential[name] if r["task"] in multi)
        after = statistics.median(r["duration_ms"] for r in parallel[name] if r["task"] in multi)
        rows.append({"harness": name, "tasks": sorted(multi), "sequential_p50_ms": before,
                     "parallel_p50_ms": after, "saved_ms": before - after})  # fmt: skip
    return sorted(rows, key=lambda row: -row["saved_ms"])


def context_trimming(raw: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Per harness, on the tasks where some harness trimmed its context: what that changed."""
    trimmed = {r["task"] for runs in raw.values() for r in runs if r["trimmed_exchanges"]}
    if not trimmed:
        return []
    baseline_tokens = statistics.mean(
        r["input_tokens"] for r in raw["baseline"] if r["task"] in trimmed
    )
    rows = []
    for name, runs in raw.items():
        mine = [r for r in runs if r["task"] in trimmed]
        tokens = statistics.mean(r["input_tokens"] for r in mine)
        rows.append({"harness": name, "tasks": sorted(trimmed), "runs": len(mine),
                     "success_rate": sum(r["passed"] for r in mine) / len(mine),
                     "mean_trimmed_exchanges": statistics.mean(r["trimmed_exchanges"] for r in mine),
                     "mean_input_tokens": round(tokens),
                     "input_tokens_vs_baseline": tokens / baseline_tokens - 1})  # fmt: skip
    return sorted(rows, key=lambda row: row["mean_input_tokens"])


def cmd_bench(_args: argparse.Namespace) -> None:
    from shootout.adapters.harnesses.baseline import DEFAULT_CONTEXT_BUDGET_CHARS
    from shootout.suite.tasks import TASKS

    raw = asyncio.run(run_bench())
    tasks = len(TASKS)
    bench = {
        "method": (
            f"{WARMUP_PASSES} warm-up pass, then {MEASURED_PASSES} passes over the {tasks} tasks "
            f"({MEASURED_PASSES * tasks} runs per harness and mode); scripted fake model with a "
            f"fixed {int(FAKE_DELAY_S * 1000)} ms delay per turn and a fixed "
            f"{int(TOOL_DELAY_S * 1000)} ms delay per tool call; monotonic clock; overhead is a "
            "run's duration minus the baseline's median for the same task and mode"
        ),
        "summary": {mode: summarise(runs) for mode, runs in raw.items()},
        "parallel_gain": parallel_gain(raw["sequential"], raw["parallel"]),
        "context_trimming": context_trimming(raw["sequential"]),
        "context_budget_chars": DEFAULT_CONTEXT_BUDGET_CHARS,
        "raw": raw,
        "commit": git_commit(),
        "date": datetime.now(UTC).date().isoformat(),
        "machine": machine(),
    }
    NUMBERS.mkdir(parents=True, exist_ok=True)
    BENCH_FILE.write_text(json.dumps(bench, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {BENCH_FILE.relative_to(ROOT)}")


def langs(counts: dict[str, int]) -> str:
    return ", ".join(f"{n:,} {lang}" for lang, n in sorted(counts.items(), key=lambda i: -i[1]))


def render() -> str:
    s = json.loads(STATS_FILE.read_text(encoding="utf-8"))
    b = json.loads(BENCH_FILE.read_text(encoding="utf-8"))
    size = s.get("image_size_bytes")
    image = f"{size / 1_000_000:,.0f} MB" if size else "not measured yet (CI measures it)"
    t = s["test_run"]
    lines = [
        START,
        f"<!-- generated by `make stats bench`; commit {s['commit']}, {s['date']}. Do not edit. -->",
        "",
        "| What | Number | How it was measured |",
        "|---|---|---|",
        f"| Source | {langs(s['python_source'])} lines | `scc src` (code lines, no blanks or comments) |",
        f"| Web UI | {langs(s['web_source'])} lines | `scc web/app web/components web/lib` |",
        f"| Tests | {langs(s['python_tests'])} lines | `scc tests` |",
        f"| Baseline loop | {s['baseline_loop_lines']} lines | `scc src/shootout/adapters/harnesses/baseline.py` |",
        f"| Test suite | {s['tests']} tests, {t['coverage_percent']}% line coverage, {t['wall_s']} s | `pytest --cov=shootout`, wall time on {s['machine']} |",
        f"| Runtime dependencies | {s['python_runtime_dependencies']} Python, {s['web_runtime_dependencies']} web | `[project.dependencies]`, `web/package.json` `dependencies` |",
        f"| API image | {image} | `docker image inspect` of the `Dockerfile` build |",
        "",
        f"Performance, per harness ({b['method']}; {b['machine']}; commit {b['commit']}, {b['date']}; raw results in `docs/numbers/bench.json`):",
        "",
        "| Harness | Tools | Success | p50 ms | p95 ms | Overhead vs baseline p50 / p95 ms | Tokens in / out (mean) | Peak concurrent tool calls |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for mode, rows in b["summary"].items():
        for row in rows:
            lines.append(
                f"| {row['harness']} | {mode} | {row['success_rate']:.0%} | {row['p50_ms']:.0f} | "
                f"{row['p95_ms']:.0f} | {row['overhead_p50_ms']:+.0f} / {row['overhead_p95_ms']:+.0f} | "
                f"{row['mean_input_tokens']} / {row['mean_output_tokens']} | {row['peak_tool_concurrency']} |"
            )
    gain = b["parallel_gain"]
    tasks = ", ".join(f"`{task}`" for task in gain[0]["tasks"]) if gain else "none"
    lines += [
        "",
        f"Parallel tool calls, on the tasks that ask for several calls in one turn ({tasks}); "
        "median run time per harness, same runs as above:",
        "",
        "| Harness | One at a time p50 ms | Concurrent p50 ms | Saved ms |",
        "|---|---|---|---|",
    ]
    for row in gain:
        lines.append(
            f"| {row['harness']} | {row['sequential_p50_ms']:.0f} | {row['parallel_p50_ms']:.0f} | "
            f"{row['saved_ms']:+.0f} |"
        )
    trimming = b.get("context_trimming", [])
    if trimming:
        tasks = ", ".join(f"`{task}`" for task in trimming[0]["tasks"])
        lines += [
            "",
            f"Context trimming, on the tasks that outgrow the baseline's "
            f"{b['context_budget_chars']:,}-character budget ({tasks}); tools one at a time, "
            "same runs as above:",
            "",
            "| Harness | Exchanges left out per run | Tokens in (mean) | Tokens in vs baseline | Success |",
            "|---|---|---|---|---|",
        ]
        for row in trimming:
            lines.append(
                f"| {row['harness']} | {row['mean_trimmed_exchanges']:.0f} | "
                f"{row['mean_input_tokens']:,} | {row['input_tokens_vs_baseline']:+.0%} | "
                f"{row['success_rate']:.0%} |"
            )
    lines.append(END)
    return "\n".join(lines)


def replace_section(readme: str, section: str) -> str:
    before, rest = readme.split(START, 1)
    _, after = rest.split(END, 1)
    return before + section + after


def cmd_render(_args: argparse.Namespace) -> None:
    README.write_text(
        replace_section(README.read_text(encoding="utf-8"), render()), encoding="utf-8"
    )
    print("README.md numbers updated")


def cmd_check(_args: argparse.Namespace) -> None:
    readme = README.read_text(encoding="utf-8")
    problems = []
    if replace_section(readme, render()) != readme:
        problems.append("README.md table differs from docs/numbers/*.json: run `make numbers`")
    committed = json.loads(STATS_FILE.read_text(encoding="utf-8"))
    for key, value in deterministic().items():
        if committed.get(key) != value:
            problems.append(
                f"{key} is {value}, committed stats say {committed.get(key)}: run `make stats`"
            )
    if problems:
        sys.exit("\n".join(problems))
    print("numbers are current")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    stats = commands.add_parser("stats")
    stats.add_argument("--image-size-bytes", type=int)
    commands.add_parser("bench")
    commands.add_parser("render")
    commands.add_parser("check")
    args = parser.parse_args()
    {"stats": cmd_stats, "bench": cmd_bench, "render": cmd_render, "check": cmd_check}[
        args.command
    ](args)


if __name__ == "__main__":
    main()
