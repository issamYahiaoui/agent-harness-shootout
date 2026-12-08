"""Every harness yields the same trace shape through the port decorators (ADR 0004)."""

from collections.abc import Generator
from dataclasses import dataclass

import pytest
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import InMemoryLogRecordExporter, SimpleLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import HistogramDataPoint, InMemoryMetricReader
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from shootout.adapters.harnesses.registry import create_harness, harness_names
from shootout.adapters.models.scripted import ScriptedModelSource
from shootout.adapters.telemetry.otel import (
    Instruments,
    OtelRunObserver,
    TracedHarness,
    TracedModelSource,
    TracedToolEnvironment,
)
from shootout.adapters.tools.mcp_toolbox import McpToolEnvironment
from shootout.application.run_tasks import RunTasks
from shootout.domain.task import Limits
from shootout.suite.scripts import SCRIPTS
from shootout.suite.tasks import get_task
from tests.contract.test_openai_compatible_suite import STREAMING


@dataclass
class Captured:
    instruments: Instruments
    spans: InMemorySpanExporter
    metrics: InMemoryMetricReader
    logs: InMemoryLogRecordExporter


@pytest.fixture
def captured() -> Generator[Captured]:
    spans, metrics, logs = (
        InMemorySpanExporter(),
        InMemoryMetricReader(),
        InMemoryLogRecordExporter(),
    )
    tracer_provider = TracerProvider()
    tracer_provider.add_span_processor(SimpleSpanProcessor(spans))
    logger_provider = LoggerProvider()
    logger_provider.add_log_record_processor(SimpleLogRecordProcessor(logs))
    meter_provider = MeterProvider(metric_readers=[metrics])
    instruments = Instruments.create(
        tracer_provider.get_tracer("test"),
        meter_provider.get_meter("test"),
        logger_provider.get_logger("test"),
        commit="abc123",
    )
    yield Captured(instruments, spans, metrics, logs)
    tracer_provider.shutdown()
    meter_provider.shutdown()
    logger_provider.shutdown()


def by_name(spans: tuple[ReadableSpan, ...], prefix: str) -> list[ReadableSpan]:
    return [span for span in spans if span.name.startswith(prefix)]


@pytest.mark.parametrize("harness_name", harness_names())
async def test_one_trace_per_run_with_chat_and_tool_spans(
    harness_name: str, captured: Captured, tool_env: McpToolEnvironment
) -> None:
    i = captured.instruments
    models = TracedModelSource(ScriptedModelSource(SCRIPTS), i)
    harness = TracedHarness(create_harness(harness_name, models), i)
    use_case = RunTasks(harness, TracedToolEnvironment(tool_env, i), Limits(), OtelRunObserver(i))
    run = await use_case.run_one(get_task("fetch-calc-order-total"))
    assert run.passed

    spans = captured.spans.get_finished_spans()
    [root] = by_name(spans, "invoke_agent")
    assert root.name == f"invoke_agent {harness_name}"
    assert root.attributes is not None
    assert root.attributes["gen_ai.agent.name"] == harness_name
    chats = by_name(spans, "chat ")
    tools = by_name(spans, "execute_tool ")
    assert len(chats) == 3  # two tool turns and the answer
    assert [span.name for span in tools] == [
        "execute_tool fetch",
        "execute_tool fetch",
        "execute_tool calculator",
    ]
    assert root.context is not None
    trace_id = root.context.trace_id
    for span in [*chats, *tools]:
        assert span.context is not None
        assert span.context.trace_id == trace_id, span.name
        assert span.attributes is not None
        assert "gen_ai.tool.call.arguments" not in span.attributes
        assert "gen_ai.input.messages" not in span.attributes
    assert all(
        chat.parent is not None and chat.parent.span_id == root.context.span_id for chat in chats
    )

    [event] = captured.logs.get_finished_logs()
    record = event.log_record
    assert record.event_name == "gen_ai.evaluation.result"
    assert record.attributes is not None
    assert record.attributes["gen_ai.evaluation.score.label"] == "pass"
    assert record.attributes["vcs.ref.head.revision"] == "abc123"

    data = captured.metrics.get_metrics_data()
    assert data is not None
    names = {
        metric.name
        for resource in data.resource_metrics
        for scope in resource.scope_metrics
        for metric in scope.metrics
    }
    assert {
        "gen_ai.invoke_agent.duration",
        "gen_ai.client.inference.duration",
        "gen_ai.client.inference.usage.input_tokens",
        "gen_ai.execute_tool.duration",
        "shootout.runs",
    } <= names


def histogram_points(captured: Captured, name: str) -> list[HistogramDataPoint]:
    data = captured.metrics.get_metrics_data()
    assert data is not None
    return [
        point
        for resource in data.resource_metrics
        for scope in resource.scope_metrics
        for metric in scope.metrics
        if metric.name == name
        for point in metric.data.data_points
        if isinstance(point, HistogramDataPoint)
    ]


@pytest.mark.parametrize("harness_name", harness_names())
async def test_streamed_model_calls_report_time_to_first_chunk(
    harness_name: str, captured: Captured, tool_env: McpToolEnvironment
) -> None:
    delay_s = 0.02
    i = captured.instruments
    models = TracedModelSource(ScriptedModelSource(SCRIPTS, delay_s=delay_s), i)
    harness = create_harness(harness_name, models)
    run = await RunTasks(harness, tool_env, Limits()).run_one(get_task("fetch-calc-order-total"))
    assert run.passed

    streams = harness_name in STREAMING
    chats = by_name(captured.spans.get_finished_spans(), "chat ")
    assert len(chats) == 3
    for chat in chats:
        assert chat.attributes is not None
        assert chat.attributes["gen_ai.request.stream"] is streams
        output_tokens = chat.attributes["gen_ai.usage.output_tokens"]
        assert isinstance(output_tokens, int)
        assert output_tokens > 0
        first_chunk = chat.attributes.get("gen_ai.response.time_to_first_chunk")
        if streams:
            assert isinstance(first_chunk, float)
            assert first_chunk >= delay_s
        else:
            assert first_chunk is None

    points = histogram_points(captured, "gen_ai.client.inference.time_to_first_chunk")
    if streams:
        [point] = points
        assert point.count == 3
        assert point.min >= delay_s
        assert dict(point.attributes or {})["gen_ai.request.model"] == "scripted-fake"
    else:
        assert points == []
