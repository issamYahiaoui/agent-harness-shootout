"""Ports: the interfaces the use cases need. Adapters implement them."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass

from shootout.domain.messages import Message, ModelResponse, ToolSpec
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
    """One chat completion per call. Every LLM call in the project goes through this port."""

    @property
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    async def complete(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> ModelResponse: ...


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
