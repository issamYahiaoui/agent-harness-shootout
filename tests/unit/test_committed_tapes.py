"""The committed tapes cover the whole suite, so a new task or harness is re-recorded with it."""

import json
from pathlib import Path

from shootout.adapters.harnesses.registry import harness_names
from shootout.suite.tasks import TASKS

TAPES = Path(__file__).resolve().parents[2] / "tapes"


def _recorded_runs() -> list[tuple[str, str]]:
    lines = (TAPES / "results.txt").read_text().splitlines()
    return [(line.split()[0], line.split()[1]) for line in lines if line.strip()]


def test_results_list_every_harness_on_every_task_once() -> None:
    expected = sorted((harness, task.id) for harness in harness_names() for task in TASKS)
    assert sorted(_recorded_runs()) == expected, "re-record the tapes with 'make tapes-record'"


def test_every_tape_is_a_chat_completions_exchange_without_a_key() -> None:
    tapes = sorted(TAPES.glob("*.json"))
    assert tapes, "no tapes committed in tapes/"
    for path in tapes:
        tape = json.loads(path.read_text())
        assert tape["request"]["path"] == "/v1/chat/completions", path.name
        headers = {name.lower() for name in tape["request"].get("headers", {})}
        assert "authorization" not in headers, path.name
