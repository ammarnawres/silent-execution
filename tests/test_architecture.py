"""Vérifie les frontières promises : couches, isolement du poste et accès à la restauration."""

import ast
import sys
from pathlib import Path

import pytest

from silent_execution.core.engine import SimulationEngine
from silent_execution.core.model import Source
from silent_execution.core.scenarios import CATALOG

PACKAGE = Path(__file__).resolve().parents[1] / "src" / "silent_execution"
SYSTEM = {
    "os",
    "pathlib",
    "shutil",
    "subprocess",
    "socket",
    "ssl",
    "http",
    "urllib",
    "requests",
    "ctypes",
    "winreg",
    "sqlite3",
    "tempfile",
    "glob",
    "multiprocessing",
    "threading",
    "asyncio",
    "io",
    "importlib",
    "pickle",
    "signal",
    "mmap",
    "webbrowser",
    "ftplib",
    "smtplib",
}


def imports_of(path: Path) -> set[str]:
    """Modules importés, en nom absolu."""
    package = ["silent_execution", *path.relative_to(PACKAGE).parent.parts]
    found = set()
    for node in ast.walk(ast.parse(path.read_text("utf-8"))):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = package[: len(package) - node.level + 1] if node.level else []
            module = ".".join([*base, *([node.module] if node.module else [])])
            found |= {module} | {f"{module}.{alias.name}" for alias in node.names}
    return found


def files_in(*parts: str) -> list[Path]:
    return sorted(PACKAGE.joinpath(*parts).rglob("*.py"))


@pytest.mark.parametrize("path", files_in("core") + files_in("calculator"), ids=lambda p: p.stem)
def test_pure_layers_import_nothing_from_the_system(path):
    names = imports_of(path)
    assert not {n.split(".")[0] for n in names} & (SYSTEM | {"PySide6"})
    assert not any(n.startswith(("silent_execution.ui", "silent_execution.infra")) for n in names)


@pytest.mark.parametrize("path", files_in(), ids=lambda p: "/".join(p.parts[-2:]))
def test_no_dynamic_execution_nor_direct_open(path):
    calls = {
        n.func.id
        for n in ast.walk(ast.parse(path.read_text("utf-8")))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    }
    assert not calls & {"eval", "exec", "compile", "__import__", "open"}


@pytest.mark.parametrize("path", files_in("ui", "calculator"), ids=lambda p: p.stem)
def test_calculator_ui_ignores_the_simulation(path):
    names = imports_of(path)
    assert not any(
        n.startswith(
            (
                "silent_execution.core",
                "silent_execution.infrastructure",
                "silent_execution.ui.dashboard",
            )
        )
        for n in names
    )
    assert ".restore" not in path.read_text("utf-8")


def test_only_the_exporter_and_the_pdf_writer_can_write():
    writers = [
        p.relative_to(PACKAGE).as_posix()
        for p in files_in()
        if any(
            word in p.read_text("utf-8")
            for word in (".open(", "write_text", "write_bytes", "QPdfWriter", "QFile(")
        )
    ]
    assert writers == ["infrastructure/exporter.py", "ui/dashboard/window.py"]


def test_restore_authority_is_requested_in_one_place():
    users = [
        p.relative_to(PACKAGE).as_posix()
        for p in files_in()
        if "issue_restore_authority(" in p.read_text("utf-8")
    ]
    assert users == ["app.py", "core/engine.py"]


_recorded: list[str] | None = None


def _hook(event: str, _args: tuple) -> None:
    if _recorded is not None and event.startswith(
        ("open", "os.", "shutil.", "socket.", "subprocess.", "winreg.", "ctypes.", "urllib.")
    ):
        # La mesure de couverture liste des dossiers pour son propre compte : on l'écarte.
        caller = Path(sys._getframe(1).f_code.co_filename)
        if caller.parent.name != "coverage":
            _recorded.append(f"{event} ({caller.name})")


def test_simulation_touches_nothing_on_the_machine():
    """Rejoue tous les scénarios sous un hook d'audit de l'interpréteur Python."""
    global _recorded
    sys.addaudithook(_hook)
    _recorded = []
    try:
        for scenario in CATALOG:
            engine = SimulationEngine(scenario)
            authority = engine.issue_restore_authority()
            engine.run(Source.CALCULATOR)
            authority.restore_all()
        seen = list(_recorded)
        with open(__file__, encoding="utf-8"):  # témoin : le hook voit bien une ouverture
            pass
        witness = _recorded[len(seen) :]
    finally:
        _recorded = None
    assert seen == [] and any(event.startswith("open ") for event in witness)
