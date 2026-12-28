"""Cartes, tableaux et graphiques dessinés pour le dashboard."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core.model import FileState, Outcome
from .theme import DARK, Theme

TONES = {
    Outcome.SUCCESS: ("✓", "good"),
    Outcome.NO_CHANGE: ("•", "warning"),
    Outcome.MISSING: ("!", "warning"),
    Outcome.DENIED: ("✕", "critical"),
    Outcome.INFO: ("", ""),
}
STATE_TONES = {FileState.AVAILABLE: ("✓", "good"), FileState.BLOCKED: ("✕", "critical")}


def set_props(widget: QWidget, **props: object) -> None:
    if any(widget.property(k) != v for k, v in props.items()):
        for name, value in props.items():
            widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


def text(content: str = "", role: str = "", wrap: bool = False) -> QLabel:
    item = QLabel(content)
    item.setTextFormat(Qt.TextFormat.PlainText)
    if role:
        item.setProperty("role", role)
    item.setWordWrap(wrap)
    return item


def push(label: str, action: Callable[[], object], role: str = "", tip: str = "") -> QPushButton:
    item = QPushButton(label)
    if role:
        item.setProperty("role", role)
    item.setToolTip(tip)
    item.setCursor(Qt.CursorShape.PointingHandCursor)
    item.clicked.connect(lambda _checked=False: action())
    return item


class Card(QFrame):
    def __init__(self, title: str = "", subtitle: str = "") -> None:
        super().__init__()
        self.setProperty("role", "card")
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(16, 14, 16, 14)
        self.column.setSpacing(8)
        if title:
            self.column.addWidget(text(title, "heading"))
        if subtitle:
            self.column.addWidget(text(subtitle, "muted", wrap=True))


class Kpi(Card):
    def __init__(self, title: str) -> None:
        super().__init__()
        self.column.setSpacing(0)
        self.value = text("0", "kpi")
        self.note = text("", "muted")
        self.column.addWidget(text(title, "muted"))
        self.column.addWidget(self.value)
        self.column.addWidget(self.note)

    def show_value(self, value: object, note: str = "", tone: str = "") -> None:
        self.value.setText(str(value))
        self.note.setText(note)
        set_props(self.value, tone=tone)


class Table(QTableWidget):
    def __init__(self, headers: Sequence[str], stretch: int = -1) -> None:
        super().__init__(0, len(headers))
        self.setHorizontalHeaderLabels(list(headers))
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(34)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        header = self.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setHighlightSections(False)
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(
            stretch if stretch >= 0 else len(headers) - 1, QHeaderView.ResizeMode.Stretch
        )
        self.theme = DARK

    def set_width(self, column: int, width: int) -> None:
        self.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
        self.setColumnWidth(column, width)

    def scroll_sideways(self) -> None:
        """Laisse la dernière colonne prendre sa largeur réelle, avec défilement horizontal."""
        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setStretchLastSection(True)

    def fill(self, rows: Sequence[Sequence[object]]) -> None:
        """Une cellule est une valeur, ou un couple ``(texte, ton)`` pour la colorer."""
        self.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, cell in enumerate(row):
                content, tone = cell if isinstance(cell, tuple) else (cell, "")
                item = QTableWidgetItem(str(content))
                item.setToolTip(str(content))
                if tone:
                    item.setForeground(QColor(getattr(self.theme, tone)))
                self.setItem(r, c, item)

    def fit_height(self, limit: int = 12) -> None:
        rows = min(max(1, self.rowCount()), limit)
        self.setFixedHeight(40 + rows * 34 + 4)


class Chart(QWidget):
    """Base commune : couleurs du thème, survol et état vide."""

    def __init__(self, height: int) -> None:
        super().__init__()
        self.theme: Theme = DARK
        self.setMinimumHeight(height)
        self.setMouseTracking(True)
        self._pointer: QPointF | None = None

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(360, self.minimumHeight())

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        self._pointer = event.position()
        self.update()

    def leaveEvent(self, _event) -> None:  # noqa: N802
        self._pointer = None
        self.update()

    def begin(self) -> QPainter:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        font = painter.font()
        font.setPixelSize(12)
        painter.setFont(font)
        return painter

    def tooltip(self, painter: QPainter, anchor: QPointF, content: str) -> None:
        metrics = painter.fontMetrics()
        lines = content.split("\n")
        width = max(metrics.horizontalAdvance(s) for s in lines) + 20
        height = 18 * len(lines) + 10
        x = anchor.x() + 12
        if x + width > self.width():
            x = max(0, anchor.x() - width - 12)
        y = max(0, min(anchor.y() - height - 6, self.height() - height))
        painter.setPen(QPen(QColor(self.theme.line), 1))
        painter.setBrush(QColor(self.theme.raised))
        painter.drawRoundedRect(QRectF(x, y, width, height), 5, 5)
        painter.setPen(QColor(self.theme.text))
        for i, line in enumerate(lines):
            painter.drawText(QPointF(x + 10, y + 19 + i * 18), line)


class UnavailableChart(Chart):
    """Fichiers distincts indisponibles après chaque événement, en escalier."""

    def __init__(self) -> None:
        super().__init__(210)
        self.values: list[int] = [0]
        self.captions: list[str] = ["État initial"]
        self.total = 1

    def set_data(self, values: list[int], captions: list[str], total: int) -> None:
        self.values, self.captions, self.total = values, captions, max(1, total)
        self.setAccessibleName("Fichiers indisponibles : " + ", ".join(map(str, values)))
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = self.begin()
        area = QRectF(34, 14, self.width() - 60, self.height() - 44)
        top = self.total

        def y_of(value: float) -> float:
            return area.bottom() - area.height() * value / top

        step = max(1, -(-top // 4))
        ticks = list(range(0, top + 1, step))
        for tick in ticks:
            y = y_of(tick)
            painter.setPen(QPen(QColor(self.theme.line), 1))
            painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
            painter.setPen(QColor(self.theme.muted))
            painter.drawText(
                QRectF(0, y - 9, 26, 18),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                str(tick),
            )
        painter.setPen(QColor(self.theme.muted))
        painter.drawText(
            QRectF(area.left(), area.bottom() + 8, area.width(), 18),
            Qt.AlignmentFlag.AlignLeft,
            "État initial, puis un pas par tentative de blocage ou restauration",
        )
        count = len(self.values)
        gap = area.width() / max(1, count - 1) if count > 1 else 0
        points = [QPointF(area.left() + i * gap, y_of(v)) for i, v in enumerate(self.values)]
        line = QPainterPath(points[0])
        for a, b in zip(points, points[1:], strict=False):
            line.lineTo(b.x(), a.y())
            line.lineTo(b)
        color = QColor(self.theme.series)
        if count > 1:
            wash = QPainterPath(line)
            wash.lineTo(points[-1].x(), area.bottom())
            wash.lineTo(points[0].x(), area.bottom())
            fill = QColor(color)
            fill.setAlphaF(0.10)
            painter.fillPath(wash, fill)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(color, 2))
            painter.drawPath(line)
        self._dot(painter, points[-1], color)
        painter.setPen(QColor(self.theme.text))
        if count > 1:
            painter.drawText(QPointF(points[-1].x() + 10, points[-1].y() + 5), str(self.values[-1]))
        if self._pointer is not None and count > 1:
            index = max(0, min(count - 1, round((self._pointer.x() - area.left()) / gap)))
            point = points[index]
            painter.setPen(QPen(QColor(self.theme.muted), 1))
            painter.drawLine(QPointF(point.x(), area.top()), QPointF(point.x(), area.bottom()))
            self._dot(painter, point, color)
            value = self.values[index]
            self.tooltip(painter, point, f"{self.captions[index]}\n{value} indisponible(s)")

    def _dot(self, painter: QPainter, point: QPointF, color: QColor) -> None:
        painter.setPen(QPen(QColor(self.theme.card), 2))
        painter.setBrush(color)
        painter.drawEllipse(point, 5, 5)


class BarChart(Chart):
    """Barres horizontales d'une seule mesure (des nombres d'événements ou de fichiers)."""

    def __init__(self, rows: int) -> None:
        super().__init__(rows * 38 + 6)
        self.rows: list[tuple[str, int, str]] = []

    def set_data(self, rows: list[tuple[str, int, str]]) -> None:
        self.rows = rows
        self.setAccessibleName(", ".join(f"{name} : {value}" for name, value, _ in rows))
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        if not self.rows:
            return
        painter = self.begin()
        metrics = painter.fontMetrics()
        left = max(metrics.horizontalAdvance(name) for name, _, _ in self.rows) + 14
        top = max(1, *(value for _, value, _ in self.rows))
        room = max(10, self.width() - left - 40)
        band = self.height() / len(self.rows)
        for i, (name, value, _note) in enumerate(self.rows):
            y = i * band + band / 2
            painter.setPen(QColor(self.theme.muted))
            painter.drawText(
                QRectF(0, y - 10, left - 12, 20),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                name,
            )
            painter.setPen(QPen(QColor(self.theme.line), 1))
            painter.drawLine(QPointF(left, y - band / 2), QPointF(left, y + band / 2))
            width = room * value / top
            if value:
                bar = QPainterPath()
                bar.setFillRule(Qt.FillRule.WindingFill)
                bar.addRoundedRect(QRectF(left, y - 8, width, 16), 4, 4)
                bar.addRect(QRectF(left, y - 8, min(6.0, width), 16))
                painter.fillPath(bar.simplified(), QColor(self.theme.series))
            painter.setPen(QColor(self.theme.text))
            painter.drawText(QPointF(left + width + 8, y + 5), str(value))
        if self._pointer is not None:
            index = int(self._pointer.y() // band)
            if 0 <= index < len(self.rows):
                name, value, note = self.rows[index]
                self.tooltip(painter, self._pointer, f"{name} : {value}\n{note}")


def row(*widgets: QWidget, stretch: bool = True) -> QHBoxLayout:
    line = QHBoxLayout()
    line.setSpacing(8)
    for widget in widgets:
        line.addWidget(widget)
    if stretch:
        line.addStretch(1)
    return line
