"""Integration test for the tool adapters: FastMCP server, MCP client and fixture HTTP server."""

import time

from shootout.adapters.tools.delayed import DelayedToolEnvironment
from shootout.adapters.tools.mcp_toolbox import McpToolEnvironment


async def test_lists_the_five_tools_with_json_schemas(tool_env: McpToolEnvironment) -> None:
    async with tool_env.open() as tools:
        specs = {spec.name: spec for spec in await tools.specs()}
    assert sorted(specs) == ["calculator", "fetch", "notebook_read", "notebook_write", "search"]
    assert specs["calculator"].parameters["required"] == ["expression"]
    assert specs["search"].description.startswith("Search the internal company documents")
    assert sorted(n for n, s in specs.items() if not s.read_only) == ["notebook_write"]


async def test_calculator_and_search(tool_env: McpToolEnvironment) -> None:
    async with tool_env.open() as tools:
        calc = await tools.call("calculator", {"expression": "4200 + 3150 + 2700"})
        found = await tools.call("search", {"query": "Kestrel founded", "limit": 1})
        bad = await tools.call("calculator", {"expression": "import os"})
    assert calc.result == 10050
    assert isinstance(found.result, list)
    assert len(found.result) == 1
    first = found.result[0]
    assert isinstance(first, dict)
    assert (first["id"], first["title"]) == ("history", "Company history")
    assert "Mara Voss" in str(first["text"])
    assert bad.error is not None
    assert "not an arithmetic expression" in bad.error


async def test_fetch_goes_over_http(tool_env: McpToolEnvironment) -> None:
    async with tool_env.open() as tools:
        order = await tools.call("fetch", {"path": "/orders/A102"})
        missing = await tools.call("fetch", {"path": "/orders/ZZZ"})
        escape = await tools.call("fetch", {"path": "http://example.com/"})
    assert isinstance(order.result, dict)
    assert order.result["status"] == "held at customs"
    assert missing.error is not None
    assert "404" in missing.error
    assert escape.error is not None


async def test_notebook_keeps_state_within_a_run_only(tool_env: McpToolEnvironment) -> None:
    async with tool_env.open() as tools:
        await tools.call("notebook_write", {"key": "ops", "text": "dock 7 closed"})
        read = await tools.call("notebook_read", {"key": "ops"})
    assert read.result == "dock 7 closed"
    async with tool_env.open() as fresh:
        gone = await fresh.call("notebook_read", {"key": "ops"})
    assert gone.error is not None
    assert "no note" in gone.error


async def test_unknown_tool_is_an_error_outcome(tool_env: McpToolEnvironment) -> None:
    async with tool_env.open() as tools:
        outcome = await tools.call("delete_everything", {})
    assert outcome.error is not None


async def test_delayed_environment_adds_its_delay_to_every_call(
    tool_env: McpToolEnvironment,
) -> None:
    async with DelayedToolEnvironment(tool_env, 0.05).open() as tools:
        started = time.monotonic()
        outcome = await tools.call("calculator", {"expression": "2 + 2"})
        elapsed = time.monotonic() - started
        assert len(await tools.specs()) == 5
    assert outcome.result == 4
    assert elapsed >= 0.05
