"""Fenêtre du SOC Dashboard : navigation, lecture des scénarios, restauration, exports."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QMarginsF, Qt, QTimer
from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter, QTextDocument
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QMessageBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...core.engine import RestoreAuthority, SimulationEngine
from ...core.model import Source
from ...core.scenarios import Scenario
from ...infrastructure import exporter
from .components import Chart, Table, push, text
from .pages import PAGES, Page, ReportPage
from .theme import DARK, LIGHT, stylesheet

FILTERS = {
    "csv": "CSV (*.csv)",
    "json": "JSON (*.json)",
    "html": "HTML (*.html)",
    "pdf": "PDF (*.pdf)",
}


def write_pdf(path: Path, html: str) -> None:
    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(14, 14, 14, 14), QPageLayout.Unit.Millimeter)
    writer.setResolution(96)
    document = QTextDocument()
    document.setHtml(html)
    document.setPageSize(writer.pageLayout().paintRectPixels(96).size().toSizeF())
    document.print_(writer)
    del writer
    if not path.is_file() or not path.stat().st_size:
        raise OSError("le fichier PDF n'a pas pu être écrit")


class DashboardWindow(QWidget):
    def __init__(
        self,
        engine: SimulationEngine,
        authority: RestoreAuthority,
        open_calculator: Callable[[], object] = lambda: None,
    ) -> None:
        super().__init__()
        self.engine = engine
        self._authority = authority
        self.setObjectName("dashboard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setWindowTitle("SILENT EXECUTION : SOC Dashboard")
        self.setMinimumSize(980, 620)
        self.resize(1240, 800)
        self.theme = DARK

        self._player = QTimer(self)
        self._player.timeout.connect(self._tick)
        self.set_speed(4)
        self._later = QTimer(self, singleShot=True, interval=0)
        self._later.timeout.connect(self.refresh)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        side = QFrame()
        side.setObjectName("side")
        side.setFixedWidth(220)
        menu = QVBoxLayout(side)
        menu.setContentsMargins(12, 18, 12, 14)
        menu.setSpacing(4)
        menu.addWidget(text("SILENT EXECUTION", "brand"))
        menu.addWidget(text("Cyber Incident Simulator", "muted"))
        menu.addSpacing(16)
        self.stack = QStackedWidget()
        self.pages: list[Page] = []
        self.nav = QButtonGroup(self)
        for i, (name, kind) in enumerate(PAGES):
            page = kind(self)
            self.pages.append(page)
            self.stack.addWidget(page)
            item = push(name, lambda k=i: self.show_page(k), "nav")
            item.setCheckable(True)
            self.nav.addButton(item, i)
            menu.addWidget(item)
        menu.addStretch(1)
        menu.addWidget(
            text(
                "Données fictives en mémoire.\nAucun fichier réel n'est touché.", "muted", wrap=True
            )
        )
        menu.addSpacing(8)
        menu.addWidget(push("Ouvrir la calculatrice", open_calculator))
        self.theme_button = push("Thème clair", self.toggle_theme)
        menu.addWidget(self.theme_button)
        root.addWidget(side)
        root.addWidget(self.stack, 1)

        engine.subscribe(lambda _event: self._later.start())
        self._apply_theme()
        self.show_page(0)

    # --- affichage --------------------------------------------------------------------------
    def show_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        self.nav.button(index).setChecked(True)
        self.refresh()

    def refresh(self) -> None:
        self.pages[self.stack.currentIndex()].refresh()

    def toggle_theme(self) -> None:
        self.theme = LIGHT if self.theme is DARK else DARK
        self.theme_button.setText("Thème clair" if self.theme is DARK else "Thème sombre")
        self._apply_theme()
        self.refresh()

    def _apply_theme(self) -> None:
        self.setStyleSheet(stylesheet(self.theme))
        for kind in (Chart, Table):
            for item in self.findChildren(kind):
                item.theme = self.theme
                item.update()

    # --- simulation -------------------------------------------------------------------------
    @property
    def playing(self) -> bool:
        return self._player.isActive()

    def set_speed(self, steps_per_second: int) -> None:
        self._player.setInterval(round(1000 / steps_per_second))

    def load(self, scenario: Scenario) -> bool:
        """Ouvre une session. Renvoie ``False`` si l'utilisateur annule."""
        if self.engine.registry.unavailable and not self.confirm(
            "Changer de scénario",
            f"{self.engine.registry.unavailable} fichier(s) fictif(s) sont encore indisponibles. "
            "Ouvrir une nouvelle session sans les restaurer ? Le journal reste conservé.",
        ):
            return False
        self._player.stop()
        self.engine.load(scenario)
        return True

    def play(self) -> None:
        if not self.engine.status.running:
            self.engine.begin(Source.DASHBOARD)
        self._player.start()
        self.refresh()

    def step(self) -> None:
        if not self.engine.status.running:
            self.engine.begin(Source.DASHBOARD)
        self.engine.advance(Source.DASHBOARD)

    def _tick(self) -> None:
        if not self.engine.status.running or not self.engine.advance(Source.DASHBOARD):
            self._player.stop()
            self._later.start()

    # --- restauration -----------------------------------------------------------------------
    def restore(self, file_id: str) -> None:
        self._authority.restore(file_id)

    def restore_all(self) -> None:
        count = self.engine.registry.unavailable
        if count and self.confirm(
            "Tout restaurer", f"Rendre disponibles les {count} fichier(s) fictif(s) bloqués ?"
        ):
            self._authority.restore_all()

    def confirm(self, title: str, question: str) -> bool:
        box = QMessageBox(QMessageBox.Icon.Question, title, question, parent=self)
        yes = box.addButton("Oui", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Annuler", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        return box.clickedButton() is yes

    # --- exports ----------------------------------------------------------------------------
    def export(self, kind: str) -> None:
        name = "journal" if kind in ("csv", "json") else "rapport"
        path, _ = QFileDialog.getSaveFileName(
            self, "Exporter", f"silent_execution_{name}.{kind}", FILTERS[kind]
        )
        if path:
            self.export_to(kind, Path(path))

    def export_to(self, kind: str, path: Path) -> bool:
        """Le CSV et le JSON contiennent tout le journal, pour que la chaîne reste vérifiable."""
        journal = self.engine.journal
        try:
            if kind == "csv":
                exporter.write_text(path, exporter.to_csv(journal.events))
            elif kind == "json":
                exporter.write_text(path, exporter.to_json(journal.events))
            else:
                report = next(p for p in self.pages if isinstance(p, ReportPage))
                events = journal.session(report.chosen_session)
                html = exporter.to_html(events, events[0].target, journal.events)
                if kind == "pdf":
                    write_pdf(path, html)
                else:
                    exporter.write_text(path, html)
        except OSError as problem:
            QMessageBox.warning(self, "Export impossible", str(problem))
            return False
        self.engine.note_export(path.name)
        return True
