"""The tool server: calculator, search, fetch and a stateful notebook, defined with FastMCP (C2)."""

from typing import Annotated, Any

import httpx
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from shootout.adapters.tools.calculator import CalculatorError, evaluate, tidy
from shootout.adapters.tools.search import Document, search

_FETCH_TIMEOUT_S = 5.0
READ_ONLY = ToolAnnotations(read_only_hint=True)
"""Tools that change nothing say so, so a harness may run several of them at once."""


def build_tool_server(documents: list[Document], fetch_base_url: str) -> FastMCP:
    """A fresh server per run: the notebook starts empty every time."""
    mcp = FastMCP("shootout-tools")
    notebook: dict[str, str] = {}

    @mcp.tool(annotations=READ_ONLY)
    def calculator(
        expression: Annotated[str, Field(description="Arithmetic, e.g. '(2 + 3) * 4.5'")],
    ) -> int | float:
        """Evaluate an arithmetic expression with + - * / // % ** and parentheses."""
        try:
            return tidy(evaluate(expression))
        except CalculatorError as exc:
            raise ToolError(str(exc)) from exc

    @mcp.tool(name="search", annotations=READ_ONLY)
    def search_documents(
        query: Annotated[str, Field(description="Keywords to look for")],
        limit: Annotated[int, Field(ge=1, le=10)] = 3,
    ) -> list[dict[str, str]]:
        """Search the internal company documents. Returns matching documents in full."""
        return [
            {"id": doc.id, "title": doc.title, "text": doc.text}
            for doc in search(documents, query, limit)
        ]

    @mcp.tool(annotations=READ_ONLY)
    async def fetch(
        path: Annotated[str, Field(description="Path on the internal API, e.g. '/orders/A1'")],
    ) -> dict[str, Any]:
        """GET a path from the internal HTTP API and return its JSON body."""
        if not path.startswith("/") or "://" in path or ".." in path:
            raise ToolError("path must be an absolute path such as /orders/A100")
        async with httpx.AsyncClient(base_url=fetch_base_url, timeout=_FETCH_TIMEOUT_S) as client:
            response = await client.get(path)
        if not response.is_success:
            raise ToolError(f"GET {path} returned {response.status_code}")
        body: dict[str, Any] = response.json()
        return body

    @mcp.tool
    def notebook_write(
        key: Annotated[str, Field(min_length=1)],
        text: str,
    ) -> str:
        """Save text in the notebook under a key, replacing any earlier text."""
        notebook[key] = text
        return f"saved {key}"

    @mcp.tool(annotations=READ_ONLY)
    def notebook_read(key: Annotated[str, Field(min_length=1)]) -> str:
        """Read the text saved under a key in the notebook."""
        if key not in notebook:
            raise ToolError(f"no note under {key!r}; keys: {sorted(notebook)}")
        return notebook[key]

    return mcp
