"""Point d'entrée : ``python -m silent_execution``."""

from __future__ import annotations

import argparse
import sys

from PySide6.QtWidgets import QApplication

from .app import compose
from .infrastructure.host import windows_build
from .ui.calculator.theme import Preferences, Skin, skin_for


def initial_preferences(interface: str, build: int | None) -> Preferences:
    """L'interface suit le Windows du poste, sauf si l'option en impose une."""
    detected = None if build is None else skin_for(build)
    forced = {"win10": Skin.WIN10, "win11": Skin.WIN11}.get(interface)
    return Preferences(skin=forced or skin_for(build), detected=detected)


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="silent_execution", description="Simulateur pédagogique d'incident cyber"
    )
    parser.add_argument(
        "--interface",
        choices=("auto", "win10", "win11"),
        default="auto",
        help="interface de la calculatrice au démarrage (auto : selon le Windows du poste)",
    )
    options = parser.parse_args(arguments)
    qt = QApplication(sys.argv[:1])
    qt.setApplicationName("SILENT EXECUTION")
    qt.setStyle("Fusion")
    app = compose(initial_preferences(options.interface, windows_build()))
    area = qt.primaryScreen().availableGeometry()
    width = min(1240, area.width() - app.calculator.width() - 60)
    app.dashboard.resize(max(980, width), min(800, area.height() - 60))
    app.dashboard.move(area.left() + 20, area.top() + 30)
    app.calculator.move(area.right() - app.calculator.width() - 20, area.top() + 30)
    app.dashboard.show()
    app.calculator.show()
    return qt.exec()


if __name__ == "__main__":
    raise SystemExit(main())
