"""An in-memory `UsageLedger` for testing the quota use case without a database."""

from datetime import datetime
from typing import override

from shootout.application.ports import UsageLedger


class MemoryUsageLedger(UsageLedger):
    def __init__(self) -> None:
        self.admissions: dict[str, list[datetime]] = {}
        self.tokens: dict[str, int] = {}

    @override
    async def admissions_since(self, client: str, since: datetime) -> list[datetime]:
        return [at for at in self.admissions.get(client, []) if at >= since]

    @override
    async def admit(self, client: str, at: datetime, forget_before: datetime) -> None:
        kept = [old for old in self.admissions.get(client, []) if old >= forget_before]
        self.admissions[client] = [*kept, at]

    @override
    async def tokens_used(self, month: str) -> int:
        return self.tokens.get(month, 0)

    @override
    async def add_tokens(self, month: str, tokens: int) -> None:
        self.tokens[month] = self.tokens.get(month, 0) + tokens
