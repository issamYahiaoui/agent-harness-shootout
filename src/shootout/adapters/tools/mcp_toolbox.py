"""The ToolBox port over MCP: tools are listed and called through a FastMCP client."""

from collections.abc import AsyncGenerator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from pathlib import Path
from typing import Any, cast, override

from fastmcp import Client, FastMCP
from mcp.types import TextContent

from shootout.adapters.tools.search import Document, load_documents
from shootout.adapters.tools.server import build_tool_server
from shootout.application.ports import ToolBox, ToolEnvironment, ToolOutcome
from shootout.domain.messages import ToolSpec
from shootout.domain.trajectory import JsonValue

FIXTURES = Path(__file__).resolve().parents[2] / "suite" / "fixtures"


class McpToolBox(ToolBox):
    def __init__(self, client: Client[Any]) -> None:
        self._client = client
        self._specs: list[ToolSpec] | None = None

    @override
    async def specs(self) -> list[ToolSpec]:
        if self._specs is None:
            tools = await self._client.list_tools()
            self._specs = [
                ToolSpec(
                    name=tool.name,
                    description=tool.description or "",
                    parameters=cast(dict[str, JsonValue], tool.input_schema),
                    read_only=bool(tool.annotations and tool.annotations.read_only_hint),
                )
                for tool in tools
            ]
        return self._specs

    @override
    async def call(self, name: str, arguments: dict[str, JsonValue]) -> ToolOutcome:
        result = await self._client.call_tool(name, arguments, raise_on_error=False)
        text = "\n".join(block.text for block in result.content if isinstance(block, TextContent))
        if result.is_error:
            return ToolOutcome(result=None, error=text or "tool failed")
        structured = result.structured_content
        if structured is None:
            return ToolOutcome(result=text)
        wrapped = (result.meta or {}).get("fastmcp", {}).get("wrap_result", False)
        value = structured["result"] if wrapped else structured
        return ToolOutcome(result=cast(JsonValue, value))


class McpToolEnvironment(ToolEnvironment):
    """Builds a fresh in-process tool server per run and talks to it over MCP."""

    def __init__(self, fetch_base_url: str, documents: list[Document] | None = None) -> None:
        self._fetch_base_url = fetch_base_url
        self._documents = documents if documents is not None else load_documents(FIXTURES / "docs")

    @override
    def open(self) -> AbstractAsyncContextManager[ToolBox]:
        return self._open()

    @asynccontextmanager
    async def _open(self) -> AsyncGenerator[ToolBox]:
        server: FastMCP = build_tool_server(self._documents, self._fetch_base_url)
        async with Client(server) as client:
            yield McpToolBox(client)
