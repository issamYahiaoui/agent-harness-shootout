"""Typed errors raised inside the core. Mapped to stop reasons or exit codes at the edges."""


class ShootoutError(Exception):
    """Base class for every error this package raises on purpose."""


class StepLimitExceededError(ShootoutError):
    """The harness asked the model for more turns than the limits allow."""

    def __init__(self, max_turns: int) -> None:
        super().__init__(f"step limit of {max_turns} model turns reached")
        self.max_turns = max_turns


class UnknownTaskError(ShootoutError):
    def __init__(self, task_id: str) -> None:
        super().__init__(f"unknown task: {task_id}")
        self.task_id = task_id


class UnknownHarnessError(ShootoutError):
    def __init__(self, name: str, known: list[str]) -> None:
        super().__init__(f"unknown harness: {name} (known: {', '.join(known)})")
        self.name = name


class UnknownModelError(ShootoutError):
    def __init__(self, name: str, known: list[str]) -> None:
        super().__init__(f"model not available: {name} (available: {', '.join(known)})")
        self.name = name


class ScriptExhaustedError(ShootoutError):
    """A scripted fake model was asked for more turns than its script holds."""

    def __init__(self, task_id: str, turns: int) -> None:
        super().__init__(f"script for {task_id} has only {turns} turns")
        self.task_id = task_id


class ModelOutputError(ShootoutError):
    """A model returned something the port cannot represent, e.g. tool arguments that are not
    a JSON object."""
