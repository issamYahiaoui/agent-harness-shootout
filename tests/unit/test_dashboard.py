"""The dashboard only queries metrics the app emits, under Prometheus' OTLP name translation."""

import json
import re
from pathlib import Path

from shootout.adapters.telemetry import conventions as gen_ai

DASHBOARD = Path(__file__).resolve().parents[2] / "ops" / "grafana" / "dashboards" / "shootout.json"


def prometheus_names() -> set[str]:
    """OTLP to Prometheus: dots become underscores, seconds get `_seconds`, counters `_total`,
    histograms `_bucket`, `_sum` and `_count`."""
    histograms = {
        gen_ai.INVOKE_AGENT_DURATION: "_seconds",
        gen_ai.INFERENCE_DURATION: "_seconds",
        gen_ai.INFERENCE_TIME_TO_FIRST_CHUNK: "_seconds",
        gen_ai.EXECUTE_TOOL_DURATION: "_seconds",
        gen_ai.INVOKE_AGENT_TOOL_CALLS: "",
    }
    counters = [
        gen_ai.INFERENCE_INPUT_TOKENS,
        gen_ai.INFERENCE_OUTPUT_TOKENS,
        gen_ai.INFERENCE_CACHE_READ_TOKENS,
        gen_ai.RUNS,
        gen_ai.RUN_COST,
    ]
    names = {name.replace(".", "_") + "_total" for name in counters}
    for name, unit in histograms.items():
        base = name.replace(".", "_") + unit
        names |= {f"{base}_bucket", f"{base}_sum", f"{base}_count"}
    return names


def test_every_queried_metric_is_emitted() -> None:
    dashboard = json.loads(DASHBOARD.read_text(encoding="utf-8"))
    exprs = [t["expr"] for p in dashboard["panels"] for t in p.get("targets", [])]
    assert exprs
    queried = {
        m
        for e in exprs
        for m in re.findall(r"\b(?:gen_ai|shootout)_[a-z_]+?_(?:total|bucket|sum|count)\b", e)
    }
    assert len(queried) >= 8
    assert queried <= prometheus_names(), queried - prometheus_names()


def test_time_to_first_chunk_has_a_panel() -> None:
    dashboard = json.loads(DASHBOARD.read_text(encoding="utf-8"))
    exprs = " ".join(t["expr"] for p in dashboard["panels"] for t in p.get("targets", []))
    assert "gen_ai_client_inference_time_to_first_chunk_seconds_bucket" in exprs
