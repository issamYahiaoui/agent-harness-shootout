import json
import logging

import pytest

from shootout.adapters.models.scripted import ScriptedModelSource
from shootout.adapters.telemetry.logs import JsonFormatter
from shootout.adapters.telemetry.otel import collector_reachable
from shootout.application.ports import NoRunObserver
from shootout.settings import Settings
from shootout.wiring import wire


def test_telemetry_is_off_without_a_reachable_collector() -> None:
    assert not collector_reachable("http://no-such-collector.invalid:4318")
    assert not collector_reachable("http://127.0.0.1:9", wait_s=0.2)
    for endpoint in (None, "http://no-such-collector.invalid:4318"):
        wiring = wire(Settings(otel_endpoint=endpoint), ScriptedModelSource({}), "http://x")
        assert wiring.providers is None
        assert isinstance(wiring.observer, NoRunObserver)


def test_json_log_lines(caplog: pytest.LogCaptureFixture) -> None:
    record = logging.makeLogRecord({"msg": "run %s", "args": ("done",), "harness": "baseline"})
    line = json.loads(JsonFormatter().format(record))
    assert line["message"] == "run done"
    assert line["harness"] == "baseline"
    assert "trace_id" not in line  # no span is active
