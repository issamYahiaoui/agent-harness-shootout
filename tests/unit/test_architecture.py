"""Dependencies point inward: domain imports only itself, application only domain and itself."""

import ast
import sys
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "shootout"
ALLOWED = {
    "domain": {"shootout.domain"},
    "application": {"shootout.domain", "shootout.application"},
    "suite": {"shootout.domain", "shootout.suite"},
}


def imported_modules(path: Path) -> set[str]:
    modules: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


@pytest.mark.parametrize("layer", sorted(ALLOWED))
def test_layer_imports_only_stdlib_and_inner_layers(layer: str) -> None:
    for path in (PACKAGE / layer).rglob("*.py"):
        for module in imported_modules(path):
            root = module.split(".")[0]
            if root in sys.stdlib_module_names:
                continue
            assert any(module == a or module.startswith(f"{a}.") for a in ALLOWED[layer]), (
                f"{path.relative_to(PACKAGE)} imports {module}"
            )
