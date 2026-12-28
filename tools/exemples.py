"""Régénère les exemples de journaux et de rapport remis avec le projet."""

import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "windows" if sys.platform == "win32" else "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
PAUSE = 0.15  # secondes entre deux étapes, pour des horodatages distincts

from PySide6.QtWidgets import QApplication  # noqa: E402

from silent_execution.core.engine import SimulationEngine  # noqa: E402
from silent_execution.core.model import Source  # noqa: E402
from silent_execution.core.scenarios import CATALOG  # noqa: E402
from silent_execution.infrastructure import exporter  # noqa: E402
from silent_execution.ui.dashboard.window import write_pdf  # noqa: E402


def main() -> None:
    folder = ROOT / "docs" / "exemples"
    folder.mkdir(parents=True, exist_ok=True)
    qt = QApplication(sys.argv)
    for scenario in CATALOG:
        engine = SimulationEngine(scenario)
        authority = engine.issue_restore_authority()
        engine.begin(Source.CALCULATOR)
        while engine.advance(Source.CALCULATOR):
            time.sleep(PAUSE)
        for file_id in engine.registry.blocked_ids():
            time.sleep(PAUSE)
            authority.restore(file_id)
        events = engine.journal.events
        exporter.write_text(folder / f"journal_{scenario.key}.csv", exporter.to_csv(events))
        if scenario.key == "F01":
            write_pdf(folder / "rapport_F01.pdf", exporter.to_html(events, scenario.title, events))
    qt.quit()


if __name__ == "__main__":
    main()
