"""Régénère les captures d'écran de la documentation, sans afficher de fenêtre."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from silent_execution.app import compose  # noqa: E402
from silent_execution.core.engine import IncidentTrigger, SimulationEngine  # noqa: E402
from silent_execution.core.model import Source  # noqa: E402
from silent_execution.core.scenarios import UNSEEN  # noqa: E402
from silent_execution.ui.calculator.theme import Mode, Skin  # noqa: E402
from silent_execution.ui.calculator.window import CalculatorWindow  # noqa: E402


def shoot(window, path: Path, width: int, height: int) -> None:
    window.resize(width, height)
    for _ in range(4):
        QApplication.processEvents()
    window.grab().save(str(path))


def calculator(out: Path) -> None:
    engine = SimulationEngine()
    window = CalculatorWindow(IncidentTrigger(engine))
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    window.show()
    for skin in Skin:
        window.set_skin(skin)
        for mode in (Mode.LIGHT, Mode.DARK):
            window.customize(mode=mode)
            tag = skin.name.lower() + ("_clair" if mode is Mode.LIGHT else "_sombre")
            window.show_page("standard")
            for key in ("Escape", *"1234,5*8", "Enter"):
                window.stack.currentWidget().press_key(key)
            shoot(window, out / f"standard_{tag}.png", 350, 570)
    window.set_skin(Skin.WIN11)
    window.customize(mode=Mode.LIGHT)
    window.show_page("scientific")
    for key in ("(", *"3+4", ")", "^", "2", "Enter"):
        window.stack.currentWidget().press_key(key)
    shoot(window, out / "scientifique.png", 760, 600)
    window.show_page("programmer")
    for key in "48879":
        window.stack.currentWidget().press_key(key)
    shoot(window, out / "programmeur.png", 380, 660)
    window.pages["programmer"][1]._show_bits(True)
    shoot(window, out / "programmeur_bits.png", 380, 660)
    window.show_page("graphing")
    graph = window.pages["graphing"][1]
    graph.add_row()
    graph.rows[1].input.setText("a x^2 - 4")
    graph.add_row()
    graph.rows[2].input.setText("x^2 + y^2 < 9")
    graph._analyze()
    shoot(window, out / "graphique.png", 900, 600)
    window.show_page("temperature")
    window.pages["temperature"][1].digit("2")
    shoot(window, out / "convertisseur.png", 350, 570)
    window.show_page("date")
    shoot(window, out / "date.png", 350, 570)
    window.show_page("settings")
    shoot(window, out / "parametres.png", 380, 640)
    window.show_page("standard")
    window.toggle_drawer()
    shoot(window, out / "navigation.png", 350, 570)


def dashboard(out: Path) -> None:
    app = compose()
    window = app.dashboard
    window.confirm = lambda *_: True
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    window.show()
    size = (1240, 860)
    app.engine.run(Source.CALCULATOR)
    window.show_page(0)
    shoot(window, out / "dashboard_vue_ensemble.png", *size)
    window.restore("F01")
    window.restore("F02")
    window.show_page(2)
    shoot(window, out / "dashboard_restauration.png", *size)
    window.load(UNSEEN)
    app.engine.run(Source.DASHBOARD)
    window.show_page(1)
    shoot(window, out / "dashboard_scenarios.png", 1240, 1180)
    window.show_page(4)
    window.pages[4]._run_all()
    shoot(window, out / "dashboard_f01.png", *size)
    window.show_page(5)
    shoot(window, out / "dashboard_audit.png", *size)
    window.show_page(3)
    window.pages[3].table.selectRow(5)
    shoot(window, out / "dashboard_forensics.png", *size)
    window.toggle_theme()
    window.show_page(0)
    shoot(window, out / "dashboard_clair.png", *size)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "captures"
    folder.mkdir(parents=True, exist_ok=True)
    if "--dashboard" not in sys.argv:
        calculator(folder)
    dashboard(folder)
