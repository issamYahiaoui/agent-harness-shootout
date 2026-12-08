"""Telemetry as decorators around the ports: one trace per run, a span per model and tool call.

Every harness drives the same `ChatModel` and `ToolBox` ports (ADR 0002), so instrumenting
the ports gives every harness identical spans and metrics; see ADR 0004 for why the SDKs'
own instrumentation is not used. Prompts, completions, tool arguments and tool results are
never recorded.
"""

import socket
import time
from collections.abc import AsyncGenerator, Mapping, Sequence
from contextlib import AbstractAsyncContextManager, aclosing, asynccontextmanager
from dataclasses import dataclass
from typing import override
from urllib.parse import urlparse

from opentelemetry import context as otel_context
from opentelemetry import trace
from opentelemetry._logs import Logger, SeverityNumber
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.metrics import Counter, Histogram, Meter
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import Span, SpanKind, Status, StatusCode, Tracer

from shootout.adapters.telemetry import conventions as gen_ai
from shootout.application.ports import (
    AgentHarness,
    ChatModel,
    ModelSource,
    RunObserver,
    ToolBox,
    ToolEnvironment,
    ToolOutcome,
)
from shootout.domain.messages import Message, ModelResponse, StreamEvent, ToolSpec
from shootout.domain.scoring import ScoredRun
from shootout.domain.task import Limits, Task
from shootout.domain.trajectory import JsonValue, RunResult, StopReason


@dataclass(frozen=True, slots=True)
class Instruments:
    tracer: Tracer
    logger: Logger
    agent_duration: Histogram
    agent_tool_calls: Histogram
    inference_duration: Histogram
    time_to_first_chunk: Histogram
    input_tokens: Counter
    output_tokens: Counter
    cache_read_tokens: Counter
    tool_duration: Histogram
    runs: Counter
    cost: Counter
    commit: str

    @classmethod
    def create(cls, tracer: Tracer, meter: Meter, logger: Logger, commit: str) -> "Instruments":
        return cls(
            tracer=tracer,
            logger=logger,
            agent_duration=meter.create_histogram(gen_ai.INVOKE_AGENT_DURATION, unit="s"),
            agent_tool_calls=meter.create_histogram(
                gen_ai.INVOKE_AGENT_TOOL_CALLS, unit="{tool_call}"
            ),
            inference_duration=meter.create_histogram(gen_ai.INFERENCE_DURATION, unit="s"),
            time_to_first_chunk=meter.create_histogram(
                gen_ai.INFERENCE_TIME_TO_FIRST_CHUNK, unit="s"
            ),
            input_tokens=meter.create_counter(gen_ai.INFERENCE_INPUT_TOKENS, unit="{token}"),
            output_tokens=meter.create_counter(gen_ai.INFERENCE_OUTPUT_TOKENS, unit="{token}"),
            cache_read_tokens=meter.create_counter(
                gen_ai.INFERENCE_CACHE_READ_TOKENS, unit="{token}"
            ),
            tool_duration=meter.create_histogram(gen_ai.EXECUTE_TOOL_DURATION, unit="s"),
            runs=meter.create_counter(gen_ai.RUNS, unit="{run}"),
            cost=meter.create_counter(gen_ai.RUN_COST, unit="{USD}"),
            commit=commit,
        )


@dataclass(frozen=True, slots=True)
class Providers:
    tracer: TracerProvider
    meter: MeterProvider
    logger: LoggerProvider

    def shutdown(self) -> None:
        self.tracer.shutdown()
        self.meter.shutdown()
        self.logger.shutdown()


def collector_reachable(endpoint: str, wait_s: float = 20.0) -> bool:
    """True when the collector's host exists and accepts connections.

    A host that does not resolve means the `obs` compose profile is down: off at once. A host
    that resolves but refuses is still starting, so it gets up to `wait_s` seconds.
    """
    url = urlparse(endpoint)
    host = url.hostname or "localhost"
    port = url.port or (443 if url.scheme == "https" else 80)
    try:
        socket.getaddrinfo(host, port)
    except OSError:
        return False
    deadline = time.monotonic() + wait_s
    while True:
        try:
            with socket.create_connection((host, port), timeout=1.0):
                return True
        except OSError:
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.5)


def start_otlp(endpoint: str, service_name: str, commit: str) -> tuple[Providers, Instruments]:
    """OTLP over HTTP to the collector for traces, metrics and logs."""
    base = endpoint.rstrip("/")
    resource = Resource.create({"service.name": service_name, "service.version": commit})
    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{base}/v1/traces"))
    )
    reader = PeriodicExportingMetricReader(
        OTLPMetricExporter(endpoint=f"{base}/v1/metrics"), export_interval_millis=5000
    )
    meter_provider = MeterProvider(resource=resource, metric_readers=[reader])
    logger_provider = LoggerProvider(resource=resource)
    logger_provider.add_log_record_processor(
        BatchLogRecordProcessor(OTLPLogExporter(endpoint=f"{base}/v1/logs"))
    )
    providers = Providers(tracer_provider, meter_provider, logger_provider)
    instruments = Instruments.create(
        tracer_provider.get_tracer("shootout", schema_url=None),
        meter_provider.get_meter("shootout"),
        logger_provider.get_logger("shootout"),
        commit,
    )
    return providers, instruments


class TracedHarness(AgentHarness):
    """`invoke_agent {harness}`: the root span of a run."""

    def __init__(self, inner: AgentHarness, instruments: Instruments) -> None:
        self._inner = inner
        self._i = instruments

    @property
    @override
    def name(self) -> str:
        return self._inner.name

    @override
    async def run(self, task: Task, tools: ToolBox, limits: Limits) -> RunResult:
        attributes = {gen_ai.OPERATION_NAME: gen_ai.INVOKE_AGENT, gen_ai.AGENT_NAME: self.name}
        with self._i.tracer.start_as_current_span(
            f"{gen_ai.INVOKE_AGENT} {self.name}", kind=SpanKind.INTERNAL, attributes=attributes
        ) as span:
            started = time.monotonic()
            result = await self._inner.run(task, tools, limits)
            elapsed = time.monotonic() - started
            span.set_attributes(
                {
                    gen_ai.REQUEST_MODEL: result.model,
                    gen_ai.USAGE_INPUT_TOKENS: result.usage.input_tokens,
                    gen_ai.USAGE_OUTPUT_TOKENS: result.usage.output_tokens,
                    gen_ai.RESPONSE_FINISH_REASONS: [result.stop_reason.value],
                    "shootout.task.id": task.id,
                    "shootout.run.id": result.run_id,
                }
            )
            outcome = {**attributes, gen_ai.REQUEST_MODEL: result.model}
            if result.stop_reason is not StopReason.COMPLETED:
                outcome[gen_ai.ERROR_TYPE] = result.stop_reason.value
                span.set_attribute(gen_ai.ERROR_TYPE, result.stop_reason.value)
                span.set_status(Status(StatusCode.ERROR, result.error or result.stop_reason))
            self._i.agent_duration.record(elapsed, outcome)
            self._i.agent_tool_calls.record(len(result.steps), outcome)
            self._i.cost.add(result.usage.cost_usd, {gen_ai.AGENT_NAME: self.name})
            return result


class TracedModelSource(ModelSource):
    def __init__(self, inner: ModelSource, instruments: Instruments) -> None:
        self._inner = inner
        self._i = instruments

    @property
    @override
    def name(self) -> str:
        return self._inner.name

    @override
    def for_task(self, task: Task) -> ChatModel:
        # Called inside the run's `invoke_agent` span. The model keeps that context, so its
        # spans join the run's trace even when an SDK calls it from a task of its own
        # (the Claude Code CLI reaches the model through a local HTTP endpoint).
        return TracedChatModel(self._inner.for_task(task), self._i, otel_context.get_current())


class TracedChatModel(ChatModel):
    """`chat {model}` per model request, with token usage; streamed, also the first chunk's time."""

    def __init__(
        self, inner: ChatModel, instruments: Instruments, parent: otel_context.Context
    ) -> None:
        self._inner = inner
        self._i = instruments
        self._parent = parent

    @property
    @override
    def name(self) -> str:
        return self._inner.name

    @property
    @override
    def provider(self) -> str:
        return self._inner.provider

    @override
    async def complete(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> ModelResponse:
        attributes = self._attributes()
        with self._i.tracer.start_as_current_span(
            f"{gen_ai.CHAT} {self.name}",
            context=self._parent,
            kind=SpanKind.CLIENT,
            attributes={**attributes, gen_ai.REQUEST_STREAM: False},
        ) as span:
            started = time.monotonic()
            try:
                response = await self._inner.complete(messages, tools)
            except Exception as exc:
                self._failed(attributes, started, exc)
                raise
            self._finished(span, attributes, started, response)
            return response

    @override
    async def stream(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> AsyncGenerator[StreamEvent]:
        # Not made the current span: the consumer may resume this generator from another task.
        attributes = self._attributes()
        span = self._i.tracer.start_span(
            f"{gen_ai.CHAT} {self.name}",
            context=self._parent,
            kind=SpanKind.CLIENT,
            attributes={**attributes, gen_ai.REQUEST_STREAM: True},
        )
        started = time.monotonic()
        first_chunk = True
        try:
            async with aclosing(self._inner.stream(messages, tools)) as events:
                async for event in events:
                    if isinstance(event, ModelResponse):
                        self._finished(span, attributes, started, event)
                    elif first_chunk:
                        first_chunk = False
                        elapsed = time.monotonic() - started
                        span.set_attribute(gen_ai.RESPONSE_TIME_TO_FIRST_CHUNK, elapsed)
                        self._i.time_to_first_chunk.record(elapsed, attributes)
                    yield event
        except Exception as exc:
            self._failed(attributes, started, exc)
            span.record_exception(exc)
            span.set_status(Status(StatusCode.ERROR, str(exc)))
            span.set_attribute(gen_ai.ERROR_TYPE, type(exc).__name__)
            raise
        finally:
            span.end()

    def _attributes(self) -> dict[str, str]:
        return {
            gen_ai.OPERATION_NAME: gen_ai.CHAT,
            gen_ai.PROVIDER_NAME: self.provider,
            gen_ai.REQUEST_MODEL: self.name,
        }

    def _failed(self, attributes: Mapping[str, str], started: float, exc: Exception) -> None:
        failed = {**attributes, gen_ai.ERROR_TYPE: type(exc).__name__}
        self._i.inference_duration.record(time.monotonic() - started, failed)

    def _finished(
        self, span: Span, attributes: Mapping[str, str], started: float, response: ModelResponse
    ) -> None:
        self._i.inference_duration.record(time.monotonic() - started, attributes)
        usage = response.usage
        span.set_attributes(
            {
                gen_ai.USAGE_INPUT_TOKENS: usage.input_tokens,
                gen_ai.USAGE_OUTPUT_TOKENS: usage.output_tokens,
                gen_ai.USAGE_CACHE_READ_INPUT_TOKENS: usage.cached_tokens,
                gen_ai.RESPONSE_FINISH_REASONS: ["tool_calls" if response.tool_calls else "stop"],
            }
        )
        self._i.input_tokens.add(usage.input_tokens, attributes)
        self._i.output_tokens.add(usage.output_tokens, attributes)
        self._i.cache_read_tokens.add(usage.cached_tokens, attributes)


class TracedToolEnvironment(ToolEnvironment):
    def __init__(self, inner: ToolEnvironment, instruments: Instruments) -> None:
        self._inner = inner
        self._i = instruments

    @override
    def open(self) -> AbstractAsyncContextManager[ToolBox]:
        return self._open()

    @asynccontextmanager
    async def _open(self) -> AsyncGenerator[ToolBox]:
        async with self._inner.open() as toolbox:
            yield TracedToolBox(toolbox, self._i)


class TracedToolBox(ToolBox):
    """`execute_tool {tool}` per call. Arguments and results stay out of the span."""

    def __init__(self, inner: ToolBox, instruments: Instruments) -> None:
        self._inner = inner
        self._i = instruments

    @override
    async def specs(self) -> list[ToolSpec]:
        return await self._inner.specs()

    @override
    async def call(self, name: str, arguments: dict[str, JsonValue]) -> ToolOutcome:
        attributes = {
            gen_ai.OPERATION_NAME: gen_ai.EXECUTE_TOOL,
            gen_ai.TOOL_NAME: name,
            gen_ai.TOOL_TYPE: "function",
        }
        with self._i.tracer.start_as_current_span(
            f"{gen_ai.EXECUTE_TOOL} {name}", kind=SpanKind.INTERNAL, attributes=attributes
        ) as span:
            started = time.monotonic()
            outcome = await self._inner.call(name, arguments)
            if outcome.error is not None:
                attributes = {**attributes, gen_ai.ERROR_TYPE: "tool_error"}
                span.set_attribute(gen_ai.ERROR_TYPE, "tool_error")
                span.set_status(Status(StatusCode.ERROR, outcome.error))
            self._i.tool_duration.record(time.monotonic() - started, attributes)
            return outcome


class OtelRunObserver(RunObserver):
    """Emits `gen_ai.evaluation.result` per scored run, with the git commit attached."""

    def __init__(self, instruments: Instruments) -> None:
        self._i = instruments

    @override
    def run_scored(self, task: Task, scored: ScoredRun) -> None:
        result = scored.result
        label = "pass" if scored.passed else "fail"
        self._i.runs.add(
            1,
            {
                gen_ai.AGENT_NAME: result.harness,
                "shootout.outcome": label,
                "shootout.stop_reason": result.stop_reason.value,
                gen_ai.VCS_REVISION: self._i.commit,
            },
        )
        self._i.logger.emit(
            event_name=gen_ai.EVALUATION_RESULT,
            severity_number=SeverityNumber.INFO,
            attributes={
                gen_ai.EVALUATION_NAME: f"shootout.checker.{task.checker.kind}",
                gen_ai.EVALUATION_SCORE_VALUE: 1.0 if scored.passed else 0.0,
                gen_ai.EVALUATION_SCORE_LABEL: label,
                gen_ai.EVALUATION_EXPLANATION: f"stop_reason={result.stop_reason.value}",
                gen_ai.AGENT_NAME: result.harness,
                gen_ai.VCS_REVISION: self._i.commit,
                "shootout.task.id": task.id,
                "shootout.run.id": result.run_id,
            },
        )


def current_trace_ids() -> tuple[str, str] | None:
    """The current trace and span ids as hex, for log lines."""
    span_context = trace.get_current_span().get_span_context()
    if not span_context.is_valid:
        return None
    return format(span_context.trace_id, "032x"), format(span_context.span_id, "016x")
