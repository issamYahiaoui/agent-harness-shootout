"""Ports: the interfaces the use cases need. Adapters implement them."""

from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, override

from shootout.domain.messages import Message, ModelResponse, StreamEvent, ToolSpec
from shootout.domain.scoring import RunRecord, ScoredRun
from shootout.domain.task import Limits, Task
from shootout.domain.trajectory import JsonValue, RunResult


@dataclass(frozen=True, slots=True)
class ToolOutcome:
    result: JsonValue
    error: str | None = None


class ToolBox(ABC):
    """The tools one run may call. State (the notebook) lives as long as the toolbox."""

    @abstractmethod
    async def specs(self) -> list[ToolSpec]: ...

    @abstractmethod
    async def call(self, name: str, arguments: dict[str, JsonValue]) -> ToolOutcome:
        """Run one tool. Tool failures come back as `ToolOutcome.error`, never as exceptions."""


class ToolEnvironment(ABC):
    """Opens a fresh toolbox for each run, so runs never share state."""

    @abstractmethod
    def open(self) -> AbstractAsyncContextManager[ToolBox]: ...


class ChatModel(ABC):
    """One chat completion per call, whole or streamed. Every LLM call goes through this port."""

    @property
    @abstractmethod
    def name(self) -> str: ...

    @property
    @abstractmethod
    def provider(self) -> str:
        """Who serves the model, reported as `gen_ai.provider.name`."""

    @abstractmethod
    async def complete(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> ModelResponse: ...

    @abstractmethod
    def stream(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> AsyncGenerator[StreamEvent]:
        """The same turn as `complete`, while it is written: deltas, then the `ModelResponse`.

        The response is always the last item, and the only one with usage and parsed tool calls.
        """


class ModelSource(ABC):
    """Hands each run its own model. A scripted fake needs the task; a real provider ignores it."""

    @property
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    def for_task(self, task: Task) -> ChatModel: ...


class AgentHarness(ABC):
    """An agent loop: an SDK adapter or the hand-written baseline."""

    @property
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    async def run(self, task: Task, tools: ToolBox, limits: Limits) -> RunResult: ...


class HarnessFactory(Protocol):
    """Builds a harness by name, on the configured model or on the one named by `model`."""

    def __call__(self, name: str, model: str | None = None) -> AgentHarness: ...


class RunRepository(ABC):
    """Stored runs. The leaderboard is computed from what is stored here."""

    @abstractmethod
    async def add(self, record: RunRecord) -> None: ...

    @abstractmethod
    async def finish(self, record_id: str, scored: ScoredRun) -> None: ...

    @abstractmethod
    async def get(self, record_id: str) -> RunRecord | None: ...

    @abstractmethod
    async def finished(self) -> list[ScoredRun]:
        """Every finished run, oldest first."""


class UsageLedger(ABC):
    """What the quotas count: admissions per client and tokens per month."""

    @abstractmethod
    async def admissions_since(self, client: str, since: datetime) -> list[datetime]: ...

    @abstractmethod
    async def admit(self, client: str, at: datetime, forget_before: datetime) -> None:
        """Record an admission; admissions before `forget_before` may be dropped."""

    @abstractmethod
    async def tokens_used(self, month: str) -> int: ...

    @abstractmethod
    async def add_tokens(self, month: str, tokens: int) -> None: ...


class RunObserver(ABC):
    """Told about every scored run, e.g. to emit evaluation telemetry. Must not raise."""

    @abstractmethod
    def run_scored(self, task: Task, scored: ScoredRun) -> None: ...


class NoRunObserver(RunObserver):
    @override
    def run_scored(self, task: Task, scored: ScoredRun) -> None:
        return None
