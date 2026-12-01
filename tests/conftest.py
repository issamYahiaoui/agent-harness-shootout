from collections.abc import Generator

import pytest

from shootout.adapters.tools.fixture_http import serve_fixtures
from shootout.adapters.tools.mcp_toolbox import FIXTURES, McpToolEnvironment


@pytest.fixture(scope="session")
def fixture_base_url() -> Generator[str]:
    with serve_fixtures(FIXTURES / "http") as base_url:
        yield base_url


@pytest.fixture
def tool_env(fixture_base_url: str) -> McpToolEnvironment:
    return McpToolEnvironment(fixture_base_url)
