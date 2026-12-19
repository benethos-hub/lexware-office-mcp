"""Which part of the package may import which, read from the source.

The package is layered, see docs/ARCHITECTURE.md section 4: the foundation every layer
stands on, then what talks to Lexware and what handles a file, then the
tools, the server, how a client reaches it, and the two commands on top. The
order holds exactly as long as nothing checks it, so this does: every import
statement in the package, including one inside a function or under
``TYPE_CHECKING``, since a deferred import is still a dependency.

A new module or subpackage fails the last test until it is given a row in
:data:`MAY_IMPORT`. That is the cost of the table, and deliberately one line.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

import benethos_lexware_office_mcp

PACKAGE = "benethos_lexware_office_mcp"
_SOURCE = Path(benethos_lexware_office_mcp.__file__).parent

# Everything else stands on these. Among them, errors stands on nothing,
# logbook on errors, and settings on both.
FOUNDATION = frozenset({"errors", "settings", "logbook"})

# Which layers a layer may import, besides itself and the package root, which
# every module may read `__version__` from. Each row allows what the layer
# uses and no more: a row that allows more says no decision, and a change
# that needs another layer adds it on purpose.
MAY_IMPORT: dict[str, frozenset[str]] = {
    "errors": frozenset(),
    "logbook": frozenset({"errors"}),
    "settings": frozenset({"errors", "logbook"}),
    "records": frozenset({"errors"}),
    "api": FOUNDATION,
    "files": FOUNDATION,
    "policy": FOUNDATION,
    "tools": FOUNDATION | {"records", "api", "files", "policy"},
    # Recipes in plain text: they name tools, never import them.
    "prompts": frozenset(),
    "server": FOUNDATION | {"tools", "prompts", "policy", "api", "files"},
    # Every MCPServer in it is the SDK's type, not this server.
    "transport": FOUNDATION,
    # The configuration interface builds a server to measure what the tools
    # cost, and is started by the command line alone.
    "configui": FOUNDATION | {"api", "policy", "server"},
    # The top: anything below it, and imported by nothing but `python -m`.
    "cli": FOUNDATION | {"files", "policy", "server", "transport", "configui"},
    "__main__": frozenset({"cli"}),
}


def _layer(module: str) -> str:
    """``benethos_lexware_office_mcp.api.client`` is in the layer ``api``."""
    parts = module.split(".")
    return parts[1] if len(parts) > 1 else ""


def _imports(path: Path) -> list[tuple[str, int]]:
    """Every module of this package that ``path`` imports, with its line."""
    relative = path.relative_to(_SOURCE).with_suffix("").parts
    # What `.` means: the package a module sits in, and for an __init__ the
    # package it is - both of which drop the last part.
    base = [PACKAGE, *relative][:-1]
    found: list[tuple[str, int]] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom):
            if node.level:
                anchor = base[: len(base) - (node.level - 1)]
                module = ".".join([*anchor, *([node.module] if node.module else [])])
            else:
                module = node.module or ""
            if module != PACKAGE and not module.startswith(f"{PACKAGE}."):
                continue
            if module == PACKAGE:
                # `from .. import logbook` names the layer in the alias.
                found += [
                    (f"{module}.{alias.name}", node.lineno) for alias in node.names
                ]
            else:
                found.append((module, node.lineno))
        elif isinstance(node, ast.Import):
            found += [
                (alias.name, node.lineno)
                for alias in node.names
                if alias.name.startswith(f"{PACKAGE}.")
            ]
    return found


def _modules() -> list[Path]:
    return sorted(_SOURCE.rglob("*.py"))


@pytest.mark.parametrize(
    "path", _modules(), ids=[p.relative_to(_SOURCE).as_posix() for p in _modules()]
)
def test_a_module_imports_only_the_layers_below_it(path: Path) -> None:
    layer = path.relative_to(_SOURCE).parts[0].removesuffix(".py")
    if layer == "__init__":
        return  # the package root, which holds the version and nothing else
    allowed = MAY_IMPORT[layer]
    wrong = [
        f"line {line}: {module}"
        for module, line in _imports(path)
        if (target := _layer(module)) not in ("", "__version__", layer)
        and target not in allowed
    ]
    assert wrong == [], f"{layer} may import {sorted(allowed)}"


def test_every_row_allows_only_what_its_layer_uses() -> None:
    """A row that allows more than its layer imports says no decision."""
    used: dict[str, set[str]] = {layer: set() for layer in MAY_IMPORT}
    for path in _modules():
        layer = path.relative_to(_SOURCE).parts[0].removesuffix(".py")
        if layer == "__init__":
            continue
        used[layer] |= {_layer(module) for module, _ in _imports(path)}
    unused = {
        layer: sorted(allowed - used[layer])
        for layer, allowed in MAY_IMPORT.items()
        if allowed - used[layer]
    }
    assert unused == {}


def test_every_layer_has_a_row() -> None:
    """A module or subpackage added without deciding where it sits fails here."""
    layers = {
        path.relative_to(_SOURCE).parts[0].removesuffix(".py") for path in _modules()
    } - {"__init__"}
    assert layers == set(MAY_IMPORT)


def test_no_layer_below_the_tools_names_a_tool() -> None:
    """A tool's name lives with the tool. Held as a string further down, it
    cannot be checked against the registry there, and a renamed tool would
    leave it pointing at nothing."""
    from benethos_lexware_office_mcp.policy import known_tools
    from benethos_lexware_office_mcp.server import build_server
    from benethos_lexware_office_mcp.settings import Settings

    build_server(Settings())  # the registry fills as the tools register
    names = set(known_tools())
    below = MAY_IMPORT["tools"]
    found = [
        f"{path.relative_to(_SOURCE).as_posix()} line {node.lineno}: {node.value}"
        for path in _modules()
        if path.relative_to(_SOURCE).parts[0].removesuffix(".py") in below
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Constant) and node.value in names
    ]
    assert names
    assert found == []


def _module_name(path: Path) -> str:
    """``api/client.py`` is ``...api.client``, ``api/__init__.py`` is ``...api``."""
    parts = path.relative_to(_SOURCE).with_suffix("").parts
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join([PACKAGE, *parts])


def _module_graph() -> dict[str, set[str]]:
    """Which module of the package imports which, by module rather than layer.

    `from . import pages` names the module `pages`, not the package it sits
    in, so a name that is a module is followed to it.
    """
    known = {_module_name(path): path for path in _modules()}
    graph: dict[str, set[str]] = {}
    for name, path in known.items():
        package = name if path.name == "__init__.py" else name.rsplit(".", 1)[0]
        found: set[str] = set()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom):
                if node.level:
                    parts = package.split(".")
                    anchor = parts[: len(parts) - (node.level - 1)]
                    module = ".".join(
                        [*anchor, *([node.module] if node.module else [])]
                    )
                else:
                    module = node.module or ""
                for alias in node.names:
                    if f"{module}.{alias.name}" in known:
                        found.add(f"{module}.{alias.name}")
                    elif module in known:
                        found.add(module)
            elif isinstance(node, ast.Import):
                found |= {alias.name for alias in node.names if alias.name in known}
        graph[name] = found - {name}
    return graph


def test_no_module_imports_itself_round_a_circle() -> None:
    """A cycle works only while one side defers its import, so none is kept.

    Peels off every module that nothing left imports or that imports nothing
    left, as a topological sort does from both ends. What stays is a cycle.
    """
    remaining = _module_graph()
    while True:
        imported = {target for targets in remaining.values() for target in targets}
        ends = [
            name
            for name, targets in remaining.items()
            if name not in imported or not targets & remaining.keys()
        ]
        if not ends:
            break
        for name in ends:
            del remaining[name]
    assert sorted(remaining) == []


# A dependency some modules may import and no other: the modules that are
# its interface to the rest of the package, see docs/ARCHITECTURE.md section 4.
# A dotted name confines that module and everything below it.
CONFINED: dict[str, frozenset[str]] = {
    # The configuration interface's templates. The server never renders a
    # page, so nothing but `setup` has a reason to load it.
    "jinja2": frozenset({"configui/templates.py"}),
    # PDF pages as pictures, for read_download.
    "pypdfium2": frozenset({"files/rendering.py"}),
    # Where configuration lives on each platform.
    "platformdirs": frozenset({"settings/locations.py"}),
    # The HTTP transports.
    "uvicorn": frozenset({"transport/http.py"}),
    "starlette": frozenset({"transport/http.py"}),
    # Lexware, and the one other server an upload may be fetched from.
    "httpx": frozenset(
        {
            "api/connection.py",
            "api/client.py",
            "api/refusal.py",
            "files/fetch.py",
        }
    ),
    # The SDK's internals, each behind the one module that needs it, so a
    # bump of mcp is read in one place. mcp.types and mcp.server.mcpserver
    # are its public face and stay free.
    "mcp.server.connection": frozenset({"server.py"}),
    "mcp.server.subscriptions": frozenset({"server.py"}),
    "mcp.server.lowlevel.server": frozenset({"server.py"}),
    "mcp.shared.exceptions": frozenset({"server.py"}),
    "mcp.server.transport_security": frozenset({"transport/http.py"}),
    "mcp.server.lowlevel.helper_types": frozenset({"files/resources.py"}),
}


def _third_party(path: Path) -> set[str]:
    """The full names of what ``path`` imports from outside the package.

    `from mcp.server.lowlevel import server` counts as
    ``mcp.server.lowlevel.server`` too, since the name may be a module.
    """
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and not node.level and node.module:
            found.add(node.module)
            found |= {f"{node.module}.{alias.name}" for alias in node.names}
        elif isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
    return found


def _under(name: str, dependency: str) -> bool:
    """``mcp.server.connection.Connection`` is under ``mcp.server.connection``."""
    return name == dependency or name.startswith(f"{dependency}.")


@pytest.mark.parametrize(("dependency", "homes"), CONFINED.items())
def test_a_confined_dependency_is_imported_in_its_homes_alone(
    dependency: str, homes: frozenset[str]
) -> None:
    importers = [
        path.relative_to(_SOURCE).as_posix()
        for path in _modules()
        if any(_under(name, dependency) for name in _third_party(path))
    ]
    assert set(importers) == homes


def test_the_server_starts_without_the_template_engine() -> None:
    """The console script imports `configui` for every start, the server's
    included, and only `setup` renders a page.

    A subprocess, because this one has imported everything by now.
    """
    script = (
        "import sys\n"
        "from benethos_lexware_office_mcp import cli, server, settings\n"
        "server.build_server(settings.Settings())\n"
        "assert 'jinja2' not in sys.modules, 'jinja2 loaded'\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, timeout=120
    )
    assert done.returncode == 0, done.stderr


def test_the_table_reads_real_imports() -> None:
    """A parser that found nothing would pass every test above."""
    graph = _module_graph()
    # `from . import pages, probe, transfer`, each a module of its own.
    assert {f"{PACKAGE}.configui.{name}" for name in ("pages", "probe")} <= graph[
        f"{PACKAGE}.configui.actions"
    ]
    tools = _imports(_SOURCE / "tools" / "files.py")
    assert {_layer(module) for module, _ in tools} >= {"api", "files", "records"}
    # `from .. import logbook`, where the layer is the name imported.
    connection = _imports(_SOURCE / "api" / "connection.py")
    assert "logbook" in {_layer(module) for module, _ in connection}
