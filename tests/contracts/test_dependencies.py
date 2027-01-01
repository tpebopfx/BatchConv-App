"""Enforce the direction of ordinary Python imports, including deferred ones."""

import ast
from graphlib import TopologicalSorter
from importlib.util import resolve_name
from pathlib import Path

import pytest

ROOT = Path("batchconv")
SOURCES = {
    ".".join(path.with_suffix("").parts).removesuffix(".__init__"): path for path in ROOT.rglob("*.py")
}


def imported_modules(node, package):
    if isinstance(node, ast.Import):
        yield from (alias.name for alias in node.names)
    elif isinstance(node, ast.ImportFrom):
        parent = resolve_name("." * node.level + (node.module or ""), package)
        for alias in node.names:
            child = f"{parent}.{alias.name}"
            yield child if child in SOURCES else parent


def imports(path, *, eager=False):
    """Ignore type-only and deferred edges only when checking startup order."""
    package = ".".join(path.parent.parts)

    def walk(node):
        if eager:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                return
            if isinstance(node, ast.If) and ast.unparse(node.test) in (
                "TYPE_CHECKING",
                "typing.TYPE_CHECKING",
            ):
                for child in node.orelse:
                    yield from walk(child)
                return
        for name in imported_modules(node, package):
            yield node.lineno, name
        for child in ast.iter_child_nodes(node):
            yield from walk(child)

    yield from walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))


def test_eager_import_graph_is_acyclic():
    graph = {
        module: {name for _, name in imports(path, eager=True) if name in SOURCES}
        for module, path in SOURCES.items()
    }
    # A module can legally import a peer through a package initializer.
    # Explicit cycles between implementations are not part of that contract.
    assert set(TopologicalSorter(graph).static_order()) == set(SOURCES)


# Check actual modules rather than a frozen list of files. New formats inside
# their owning layer inherit the same constraints without a snapshot update.
OUTER = ("api", "requests", "services", "compute", "jobs", "storage", "database", "imports")
FORBIDDEN = {
    "core": (*OUTER, "tools", "media", "formats", "encoder", "handoff", "converters"),
    "storage": ("api", "requests", "services", "compute", "jobs", "tools", "media", "formats", "encoder"),
    "media": (*OUTER, "tools", "encoder", "handoff", "converters"),
    "tools": OUTER,
    "tools.encoder": ("tools.converter", "converters"),
    "tools.encoder.planning": (
        "tools.encoder.execution",
        "tools.encoder.two_pass",
        "encoder",
        "media.ffmpeg",
    ),
    "tools.converter": ("tools.encoder", "encoder", "handoff"),
    "compute": ("api", "requests", "services", "jobs"),
    "compute.local": ("compute.colab_handoff", "handoff"),
    "compute.colab_handoff": ("compute.local", "compute.preparation", "storage"),
    "jobs": ("api", "requests", "services", "compute", "tools.converter", "tools.encoder"),
    "services": ("api", "requests"),
}


def within(name, part):
    return name == part or name.startswith(part + ".")


@pytest.mark.parametrize("layer", FORBIDDEN)
def test_layer_does_not_depend_on_consumers(layer):
    members = {name: path for name, path in SOURCES.items() if within(name, "batchconv." + layer)}
    assert members, f"Stale dependency rule for {layer}"
    violations = []
    for path in members.values():
        for line, target in imports(path):
            if any(within(target, "batchconv." + part) for part in FORBIDDEN[layer]):
                violations.append(f"{path}:{line} imports {target}")
    assert not violations, violations


def test_transport_and_platform_boundaries():
    for module, path in SOURCES.items():
        for line, target in imports(path):
            package = target.split(".")[0]
            location = f"{path}:{line} imports {target}"
            assert package not in {"batchconv_server", "kivy", "requests", "google"}, location
            if package == "flask":
                assert within(module, "batchconv.api"), location
            if package == "jnius":
                assert module in {"batchconv.formats", "batchconv.media.probe"}, location
            if package == "sqlite3":
                assert within(module, "batchconv.storage") or within(module, "batchconv.api"), location


@pytest.mark.parametrize(
    ("statement", "package", "expected"),
    [
        ("from .. import jobs", "batchconv.services", "batchconv.jobs"),
        ("from . import audio as family", "batchconv.tools.converter", "batchconv.tools.converter.audio"),
        ("from batchconv import encoder", "batchconv.jobs", "batchconv.encoder"),
        ("from ..api import create_app", "batchconv.tools", "batchconv.api"),
        ("import batchconv.services.jobs as service", "batchconv.core", "batchconv.services.jobs"),
    ],
)
def test_dependency_resolution(statement, package, expected):
    assert list(imported_modules(ast.parse(statement).body[0], package)) == [expected]
