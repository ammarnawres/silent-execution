"""Pages Calcul de la date, Convertisseurs et Graphique."""

from __future__ import annotations

import math
from collections.abc import Callable
from datetime import date

from PySide6.QtCore import QDate, QLocale, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QScrollArea,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...calculator import dates, graphing
from ...calculator.converters import UnitCategory, comparable, convert, format_result
from ...calculator.numbers import ZERO, format_entry, parse_number
from .. import icons
from .widgets import FittedText, button, label, restyle

NEGATE = "⁺⁄₋"
LEFT = Qt.AlignmentFlag.AlignLeft


# --- dates -------------------------------------------------------------------------------------
class DatePage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("page")
        column = QVBoxLayout(self)
        column.setContentsMargins(16, 8, 16, 16)
        column.setSpacing(8)
        self.kind = QComboBox()
        self.kind.addItems(["Différence entre les dates", "Ajouter ou soustraire des jours"])
        column.addWidget(self.kind)
        self.stack = QStackedWidget()
        column.addWidget(self.stack, 1)
        self.kind.currentIndexChanged.connect(self.stack.setCurrentIndex)

        gap = QWidget()
        box = QVBoxLayout(gap)
        box.setContentsMargins(0, 12, 0, 0)
        self.start, self.end = self._date_edit(), self._date_edit()
        self.gap_text = label(role="value", wrap=True)
        self.gap_days = label(role="muted")
        for item in (
            label("De", "muted"),
            self.start,
            label("À", "muted"),
            self.end,
            label("Différence", "section"),
            self.gap_text,
            self.gap_days,
        ):
            box.addWidget(item)
        box.addStretch(1)
        self.stack.addWidget(gap)

        shift = QWidget()
        box = QVBoxLayout(shift)
        box.setContentsMargins(0, 12, 0, 0)
        self.origin = self._date_edit()
        self.operation = QComboBox()
        self.operation.addItems(["Ajouter", "Soustraire"])
        self.operation.currentIndexChanged.connect(self.refresh)
        row = QHBoxLayout()
        self.amounts = {}
        for name in ("Années", "Mois", "Jours"):
            cell = QVBoxLayout()
            spin = QSpinBox()
            spin.setRange(0, 999)
            spin.valueChanged.connect(self.refresh)
            cell.addWidget(label(name, "muted"))
            cell.addWidget(spin)
            row.addLayout(cell)
            self.amounts[name] = spin
        self.shift_text = label(role="value", wrap=True)
        box.addWidget(label("De", "muted"))
        box.addWidget(self.origin)
        box.addWidget(self.operation)
        box.addLayout(row)
        box.addWidget(label("Date", "section"))
        box.addWidget(self.shift_text)
        box.addStretch(1)
        self.stack.addWidget(shift)
        self.refresh()

    def _date_edit(self) -> QDateEdit:
        edit = QDateEdit(QDate.currentDate())
        edit.setLocale(QLocale(QLocale.Language.French))
        edit.setDisplayFormat("d MMMM yyyy")
        edit.setCalendarPopup(True)
        edit.dateChanged.connect(self.refresh)
        return edit

    def refresh(self) -> None:
        if not hasattr(self, "shift_text"):
            return
        gap = dates.difference(self._read(self.start), self._read(self.end))
        self.gap_text.setText(gap.describe())
        plural = "s" if gap.total_days > 1 else ""
        self.gap_days.setText(f"{gap.total_days} jour{plural}" if gap.total_days else "")
        try:
            moved = dates.shift(
                self._read(self.origin),
                years=self.amounts["Années"].value(),
                months=self.amounts["Mois"].value(),
                days=self.amounts["Jours"].value(),
                sign=-1 if self.operation.currentIndex() else 1,
            )
            self.shift_text.setText(
                QLocale(QLocale.Language.French).toString(
                    QDate(moved.year, moved.month, moved.day), "dddd d MMMM yyyy"
                )
            )
        except ValueError as problem:
            self.shift_text.setText(str(problem))

    @staticmethod
    def _read(edit: QDateEdit) -> date:
        value = edit.date()
        return date(value.year(), value.month(), value.day())

    def press_key(self, _name: str) -> bool:
        return False


# --- convertisseurs ----------------------------------------------------------------------------
class ConverterPage(QWidget):
    def __init__(self, category: UnitCategory) -> None:
        super().__init__()
        self.setObjectName("page")
        self.category = category
        self.active = 0
        self.entry = "0"
        self.readouts, self.units = [], []
        column = QVBoxLayout(self)
        column.setContentsMargins(4, 4, 4, 4)
        column.setSpacing(2)
        for side in (0, 1):
            readout = FittedText(38, 14, align=LEFT)
            readout.clicked.connect(lambda s=side: self.activate(s))
            unit = QComboBox()
            unit.setProperty("role", "unit")
            unit.addItems([f"{u.name} ({u.symbol})" for u in category.units])
            unit.setCurrentIndex(category.default[side])
            unit.setMaxVisibleItems(12)
            unit.setMinimumContentsLength(8)
            unit.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            unit.currentIndexChanged.connect(self.refresh)
            column.addWidget(readout)
            column.addWidget(unit)
            self.readouts.append(readout)
            self.units.append(unit)
        self.about = label(role="muted", wrap=True)
        self.about.setContentsMargins(12, 4, 12, 4)
        self.about.setMinimumHeight(44)
        column.addWidget(self.about)
        self.grid = QGridLayout()
        column.addLayout(self.grid, 1)
        o, n = "operator", "number"
        rows = [
            [("", None, o), ("CE", self.clear, o), (icons.BACKSPACE, self.backspace, o)],
            [("7", None, n), ("8", None, n), ("9", None, n)],
            [("4", None, n), ("5", None, n), ("6", None, n)],
            [("1", None, n), ("2", None, n), ("3", None, n)],
            [(NEGATE, self.negate, n), ("0", None, n), (",", self.point, n)],
        ]
        for r, row in enumerate(rows):
            self.grid.setRowStretch(r, 1)
            for c, (text, action, role) in enumerate(row):
                self.grid.setColumnStretch(c, 1)
                if not text or (text == NEGATE and not category.allows_negative):
                    continue
                tip = {
                    icons.BACKSPACE: "Retour arrière",
                    NEGATE: "Positif ou négatif",
                    "CE": "Effacer l'entrée",
                }.get(text, "")
                item = button(
                    text,
                    action or (lambda d=text: self.digit(d)),
                    role=role,
                    icon=text == icons.BACKSPACE,
                    tip=tip,
                    expand=True,
                )
                self.grid.addWidget(item, r, c)
        self.refresh()

    def set_spacing(self, spacing: int) -> None:
        self.grid.setSpacing(spacing)

    def activate(self, side: int) -> None:
        """La valeur touchée devient celle que l'on saisit."""
        if side != self.active:
            self.entry = str(self._value(side))
            if "E" in self.entry or len(self.entry) > 15:
                self.entry = format(self._value(side), ".12f").rstrip("0").rstrip(".") or "0"
            self.active = side
            self._fresh = True
            self.refresh()

    _fresh = False

    def _start(self) -> str:
        if self._fresh:
            self.entry, self._fresh = "0", False
        return self.entry

    def digit(self, char: str) -> None:
        entry = self._start()
        entry = entry[:-1] + char if entry in ("0", "-0") else entry + char
        if len(entry.strip("-").replace(".", "")) <= 15:
            self.entry = entry
        self.refresh()

    def point(self) -> None:
        if "." not in self._start():
            self.entry += "."
        self.refresh()

    def negate(self) -> None:
        if self.category.allows_negative:
            self.entry = self.entry[1:] if self.entry.startswith("-") else "-" + self.entry
            self.refresh()

    def backspace(self) -> None:
        self.entry = self.entry[:-1] if self.entry[:-1] not in ("", "-") else "0"
        self.refresh()

    def clear(self) -> None:
        self.entry = "0"
        self.refresh()

    def _unit(self, side: int):  # noqa: ANN202
        return self.category.units[self.units[side].currentIndex()]

    def _value(self, side: int):  # noqa: ANN202
        value = parse_number(self.entry) or ZERO
        return (
            value
            if side == self.active
            else convert(value, self._unit(self.active), self._unit(side))
        )

    def refresh(self) -> None:
        if len(self.units) < 2:
            return
        for side, readout in enumerate(self.readouts):
            text = (
                format_entry(self.entry)
                if side == self.active
                else format_result(self._value(side), self.category)
            )
            readout.set_bold(side == self.active)
            readout.set_text(f"{text} {self._unit(side).symbol}")
        pair = (self.units[self.active].currentIndex(), self.units[1 - self.active].currentIndex())
        near = comparable(self._value(self.active), self.category, pair)
        self.about.setText(
            self.category.note or ("À peu près égal à\n" + "    ".join(near) if near else "")
        )

    def press_key(self, name: str) -> bool:
        actions: dict[str, Callable[[], None]] = {
            ",": self.point,
            ".": self.point,
            "Backspace": self.backspace,
            "Escape": self.clear,
            "Delete": self.clear,
            "F9": self.negate,
            "-": self.negate,
        }
        if name in actions:
            actions[name]()
        elif len(name) == 1 and name in "0123456789":
            self.digit(name)
        else:
            return False
        return True

    @property
    def copy_text(self) -> str:
        return format_result(self._value(1 - self.active), self.category)

    def paste(self, text: str) -> None:
        value = parse_number(text)
        if value is not None and (value >= 0 or self.category.allows_negative):
            self.entry = format(value, "f")
            self._fresh = True
            self.refresh()


# --- graphique ---------------------------------------------------------------------------------
# Trois premières teintes validées pour toutes les paires ; les suivantes sont toujours
# accompagnées du numéro de l'équation dans la liste et dans la lecture au pointeur.
CURVES = {
    False: ("#257de0", "#f47230", "#00b894", "#6a4ce2", "#ec4647", "#008a17"),
    True: ("#338ced", "#e76624", "#00a888", "#9887ef", "#eb6263", "#0aac23"),
}


class GraphCanvas(QWidget):
    moved = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setMouseTracking(True)
        self.setMinimumSize(200, 200)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.curves: list[tuple[int, graphing.Equation]] = []
        self.params: dict[str, float] = {}
        self.dark = False
        self.background, self.ink, self.muted = "#ffffff", "#000000", "#666666"
        self.center, self.scale = QPointF(0, 0), 20.0  # unités au centre, largeur visible
        self._drag: QPointF | None = None
        self._pointer: QPointF | None = None
        self._paths: list[tuple[QColor, QPainterPath, bool]] = []

    def set_palette(self, dark: bool, background: str, ink: str, muted: str) -> None:
        self.dark, self.background, self.ink, self.muted = dark, background, ink, muted
        self.rebuild()

    # --- repère -----------------------------------------------------------------------------
    @property
    def unit(self) -> float:
        """Pixels par unité, identiques sur les deux axes."""
        return max(1, self.width()) / self.scale

    def bounds(self) -> tuple[float, float, float, float]:
        half_x, half_y = self.scale / 2, self.height() / self.unit / 2
        c = self.center
        return c.x() - half_x, c.x() + half_x, c.y() - half_y, c.y() + half_y

    def to_screen(self, x: float, y: float) -> QPointF:
        limit = 1e6
        return QPointF(
            max(-limit, min(limit, self.width() / 2 + (x - self.center.x()) * self.unit)),
            max(-limit, min(limit, self.height() / 2 - (y - self.center.y()) * self.unit)),
        )

    def to_graph(self, p: QPointF) -> QPointF:
        return QPointF(
            self.center.x() + (p.x() - self.width() / 2) / self.unit,
            self.center.y() - (p.y() - self.height() / 2) / self.unit,
        )

    def zoom(self, factor: float, anchor: QPointF | None = None) -> None:
        anchor = anchor or QPointF(self.width() / 2, self.height() / 2)
        before = self.to_graph(anchor)
        self.scale = max(1e-6, min(1e9, self.scale * factor))
        self.center += before - self.to_graph(anchor)
        self.rebuild()
        self.moved.emit()

    def reset_view(self) -> None:
        self.center, self.scale = QPointF(0, 0), 20.0
        self.rebuild()
        self.moved.emit()

    # --- tracés -----------------------------------------------------------------------------
    def rebuild(self) -> None:
        x0, x1, y0, y1 = self.bounds()
        self._paths = []
        for index, equation in self.curves:
            color = QColor(CURVES[self.dark][index % len(CURVES[self.dark])])
            path = QPainterPath()
            if equation.explicit:
                for segment in graphing.sample(equation, x0, x1, y1 - y0, params=self.params):
                    path.moveTo(self.to_screen(*segment[0]))
                    for point in segment[1:]:
                        path.lineTo(self.to_screen(*point))
            else:
                columns = 120
                rows = max(20, min(240, round(columns * self.height() / max(1, self.width()))))
                grid = graphing.implicit_grid(equation, x0, x1, y0, y1, columns, rows, self.params)
                for a, b in graphing.contour(grid, x0, x1, y0, y1):
                    path.moveTo(self.to_screen(*a))
                    path.lineTo(self.to_screen(*b))
                if equation.relation != "=":
                    self._shade(equation, grid, columns, rows, color)
            self._paths.append((color, path, False))
        self.update()

    def _shade(
        self, equation: graphing.Equation, grid: list, columns: int, rows: int, color: QColor
    ) -> None:
        fill = QPainterPath()
        w, h = self.width() / columns, self.height() / rows
        for j in range(rows):
            run = None
            for i in range(columns + 1):
                inside = i < columns and equation.holds(
                    (grid[j][i] + grid[j + 1][i] + grid[j][i + 1] + grid[j + 1][i + 1]) / 4
                )
                if inside and run is None:
                    run = i
                elif not inside and run is not None:
                    fill.addRect(QRectF(run * w, self.height() - (j + 1) * h, (i - run) * w, h))
                    run = None
        self._paths.append((color, fill, True))

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(self.background))
        self._paint_axes(painter)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for color, path, filled in self._paths:
            if filled:
                wash = QColor(color)
                wash.setAlphaF(0.18)
                painter.fillPath(path, wash)
            else:
                painter.setPen(
                    QPen(
                        color,
                        2,
                        Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap,
                        Qt.PenJoinStyle.RoundJoin,
                    )
                )
                painter.drawPath(path)
        self._paint_trace(painter)

    def _paint_axes(self, painter: QPainter) -> None:
        x0, x1, y0, y1 = self.bounds()
        raw = self.scale / max(2, self.width() / 80)
        power = 10 ** math.floor(math.log10(raw))
        step = next(m * power for m in (1, 2, 5, 10) if m * power >= raw * 0.999)
        grid = QColor(self.muted)
        grid.setAlphaF(0.22)
        font = painter.font()
        font.setPixelSize(11)
        painter.setFont(font)
        origin = self.to_screen(0, 0)
        for vertical, low, high in ((True, x0, x1), (False, y0, y1)):
            for i in range(math.ceil(low / step), math.floor(high / step) + 1):
                value = i * step
                p = self.to_screen(value, 0) if vertical else self.to_screen(0, value)
                painter.setPen(QPen(QColor(self.muted) if i == 0 else grid, 1))
                if vertical:
                    painter.drawLine(QPointF(p.x(), 0), QPointF(p.x(), self.height()))
                else:
                    painter.drawLine(QPointF(0, p.y()), QPointF(self.width(), p.y()))
                position, limit = (p.x(), self.width()) if vertical else (p.y(), self.height())
                if i == 0 or not 20 < position < limit - 20:
                    continue
                painter.setPen(QColor(self.muted))
                text = f"{value:.6g}".replace(".", ",")
                if vertical:
                    y = max(2, min(self.height() - 16, origin.y() + 3))
                    painter.drawText(
                        QRectF(p.x() - 35, y, 70, 14), Qt.AlignmentFlag.AlignCenter, text
                    )
                else:
                    x = max(42, min(self.width() - 4, origin.x() - 4))
                    painter.drawText(
                        QRectF(x - 70, p.y() - 7, 68, 14), Qt.AlignmentFlag.AlignRight, text
                    )

    def _paint_trace(self, painter: QPainter) -> None:
        if self._pointer is None or self._drag is not None:
            return
        x = self.to_graph(self._pointer).x()
        best = None
        for index, equation in self.curves:
            if equation.explicit:
                y = equation.value(x, 0, self.params)
                if not math.isnan(y):
                    point = self.to_screen(x, y)
                    distance = abs(point.y() - self._pointer.y())
                    if distance < 40 and (best is None or distance < best[0]):
                        best = (distance, index, point, y)
        if best is None:
            return
        _, index, point, y = best
        colors = CURVES[self.dark]
        painter.setPen(QPen(QColor(self.background), 2))
        painter.setBrush(QColor(colors[index % len(colors)]))
        painter.drawEllipse(point, 6, 6)
        text = f"f{index + 1}  ({x:.4g} ; {y:.4g})".replace(".", ",")
        width = painter.fontMetrics().horizontalAdvance(text) + 16
        box = QRectF(
            min(point.x() + 10, self.width() - width - 4), max(4, point.y() - 32), width, 22
        )
        painter.setPen(QPen(QColor(self.muted), 1))
        painter.setBrush(QColor(self.background))
        painter.drawRect(box)
        painter.setPen(QColor(self.ink))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)

    # --- souris -----------------------------------------------------------------------------
    def resizeEvent(self, _event) -> None:  # noqa: N802
        self.rebuild()

    def wheelEvent(self, event) -> None:  # noqa: N802
        self.zoom(0.85 if event.angleDelta().y() > 0 else 1 / 0.85, event.position())

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self._drag = event.position()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        self._pointer = event.position()
        if self._drag is not None:
            self.center += self.to_graph(self._drag) - self.to_graph(event.position())
            self._drag = event.position()
            self.rebuild()
            self.moved.emit()
        self.update()

    def mouseReleaseEvent(self, _event) -> None:  # noqa: N802
        self._drag = None
        self.update()

    def leaveEvent(self, _event) -> None:  # noqa: N802
        self._pointer = None
        self.update()


class EquationRow(QFrame):
    edited = Signal()

    def __init__(self, index: int) -> None:
        super().__init__()
        self.index = index
        self.equation: graphing.Equation | None = None
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.badge = button(
            f"f{index + 1}", self._toggle, tip="Afficher ou masquer la courbe", checkable=True
        )
        self.badge.setChecked(True)
        self.badge.setFixedWidth(34)
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ex. : sin(x), y = ax+1, x²+y²=9, y > x")
        self.input.textChanged.connect(self._parse)
        row.addWidget(self.badge)
        row.addWidget(self.input, 1)

    def _toggle(self) -> None:
        self.edited.emit()

    @property
    def visible(self) -> bool:
        return self.equation is not None and self.badge.isChecked()

    def _parse(self, text: str) -> None:
        problem = ""
        self.equation = None
        if text.strip():
            try:
                self.equation = graphing.parse_equation(text)
            except graphing.GraphError as error:
                problem = str(error)
        self.input.setToolTip(problem)
        restyle(self.input, invalid=str(bool(problem)).lower())
        self.edited.emit()

    def paint_badge(self, color: str) -> None:
        shown = self.badge.isChecked()
        self.badge.setStyleSheet(
            f"background: {color if shown else 'transparent'};"
            f"color: {'#000000' if shown else color}; border: 2px solid {color};"
        )


class GraphPage(QWidget):
    MAX_EQUATIONS = 6

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("page")
        self.canvas = GraphCanvas()
        self.rows: list[EquationRow] = []
        self.sliders: dict[str, QSlider] = {}
        self.layout_ = QGridLayout(self)
        self.layout_.setContentsMargins(4, 4, 4, 4)

        self.side = QScrollArea()
        self.side.setWidgetResizable(True)
        self.side.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("scrollBody")
        self.column = QVBoxLayout(body)
        self.column.setContentsMargins(6, 0, 6, 6)
        tools = QHBoxLayout()
        for icon, action, tip in (
            (icons.PLUS, self.add_row, "Ajouter une équation"),
            (icons.ZOOM_IN, lambda: self.canvas.zoom(0.7), "Zoom avant"),
            (icons.ZOOM_OUT, lambda: self.canvas.zoom(1 / 0.7), "Zoom arrière"),
            (icons.HOME, self.canvas.reset_view, "Vue initiale"),
        ):
            item = button(icon, action, icon=True, tip=tip)
            item.setFixedSize(38, 34)
            tools.addWidget(item)
        tools.addStretch(1)
        self.column.addLayout(tools)
        self.equations = QVBoxLayout()
        self.column.addLayout(self.equations)
        self.parameters = QVBoxLayout()
        self.column.addLayout(self.parameters)
        self.column.addWidget(label("Étude sur la fenêtre visible", "section"))
        self.study = label(role="muted", wrap=True)
        self.study.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.column.addWidget(self.study)
        self.column.addStretch(1)
        self.side.setWidget(body)
        self._wide: bool | None = None
        self._arrange()

        self._timer = QTimer(self, singleShot=True, interval=200)
        self._timer.timeout.connect(self._analyze)
        self.canvas.moved.connect(self._timer.start)
        self.add_row()
        self.rows[0].input.setText("sin(x)")

    def resizeEvent(self, _event) -> None:  # noqa: N802
        self._arrange()

    def _arrange(self) -> None:
        wide = self.width() >= 560
        if wide == self._wide:
            return
        self._wide = wide
        self.layout_.removeWidget(self.canvas)
        self.layout_.removeWidget(self.side)
        self.layout_.addWidget(self.canvas, 0, 0)
        self.layout_.addWidget(self.side, 0 if wide else 1, 1 if wide else 0)
        self.layout_.setColumnStretch(0, 3)
        self.layout_.setColumnStretch(1, 2 if wide else 0)
        self.layout_.setRowStretch(0, 3)
        self.layout_.setRowStretch(1, 0 if wide else 2)

    def add_row(self) -> None:
        if len(self.rows) < self.MAX_EQUATIONS:
            row = EquationRow(len(self.rows))
            row.edited.connect(self.refresh)
            self.rows.append(row)
            self.equations.addWidget(row)
            self.refresh()
            row.input.setFocus()

    def set_palette(self, dark: bool, background: str, ink: str, muted: str) -> None:
        self.canvas.set_palette(dark, background, ink, muted)
        self.refresh()

    def refresh(self) -> None:
        shown = [r for r in self.rows if r.visible]
        names = sorted({n for r in shown for n in r.equation.parameters})
        if names != list(self.sliders):
            self._rebuild_sliders(names)
        self.canvas.params = {n: s.value() / 10 for n, s in self.sliders.items()}
        self.canvas.curves = [(r.index, r.equation) for r in shown]
        colors = CURVES[self.canvas.dark]
        for row in self.rows:
            row.paint_badge(colors[row.index % len(colors)])
        self.canvas.rebuild()
        self._timer.start()

    def _rebuild_sliders(self, names: list[str]) -> None:
        values = {n: s.value() for n, s in self.sliders.items()}
        while self.parameters.count():
            holder = self.parameters.takeAt(0).widget()
            holder.setParent(None)
            holder.deleteLater()
        self.sliders = {}
        for name in names:
            holder = QWidget()
            row = QHBoxLayout(holder)
            row.setContentsMargins(0, 0, 0, 0)
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(-100, 100)
            slider.setValue(values.get(name, 10))
            text = label()
            text.setMinimumWidth(62)

            def show(value: int, target=text, n=name) -> None:
                target.setText(f"{n} = {value / 10:g}".replace(".", ","))

            show(slider.value())
            slider.valueChanged.connect(show)
            slider.valueChanged.connect(self.refresh)
            row.addWidget(text)
            row.addWidget(slider, 1)
            self.parameters.addWidget(holder)
            self.sliders[name] = slider

    def _analyze(self) -> None:
        x0, x1, *_ = self.canvas.bounds()
        blocks = []
        for index, equation in self.canvas.curves:
            if not equation.explicit:
                blocks.append(f"f{index + 1} : relation implicite, étude non disponible")
                continue
            a = graphing.analyze(equation, x0, x1, self.canvas.params)

            def points(items: tuple) -> str:
                text = "  ".join(f"({x:.4g} ; {y:.4g})" for x, y in items[:6])
                return (text or "aucun") + (" …" if len(items) > 6 else "")

            zeros = "  ".join(f"{z:.4g}" for z in a.zeros[:8]) or "aucun"
            start = "non définie" if a.intercept is None else f"{a.intercept:.4g}"
            blocks.append(
                f"f{index + 1} : {equation.text.strip()}\nZéros : {zeros}"
                f"{' …' if len(a.zeros) > 8 else ''}\nOrdonnée à l'origine : {start}\n"
                f"Minimums : {points(a.minima)}\nMaximums : {points(a.maxima)}\n"
                f"Parité : {a.parity}"
            )
        self.study.setText("\n\n".join(blocks).replace(".", ",") or "Saisissez une équation.")

    def press_key(self, _name: str) -> bool:
        return False
