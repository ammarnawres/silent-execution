"""Petits composants réutilisés par les pages de la calculatrice."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtGui import QFont, QFontMetricsF, QPainter
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QSizePolicy, QWidget


def restyle(widget: QWidget, **properties: object) -> None:
    """Change des propriétés utilisées par la feuille de style, puis la réapplique."""
    for name, value in properties.items():
        widget.setProperty(name, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def button(
    text: str,
    action: Callable[[], object],
    *,
    role: str = "",
    icon: bool = False,
    tip: str = "",
    checkable: bool = False,
    expand: bool = False,
) -> QPushButton:
    item = QPushButton(text)
    if role:
        item.setProperty("role", role)
    if icon:
        item.setProperty("glyph", "true")
    item.setCheckable(checkable)
    item.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    item.setToolTip(tip)
    item.setAccessibleName(tip or text)
    if expand:
        item.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
    item.clicked.connect(lambda _checked=False: action())
    return item


def label(text: str = "", role: str = "", wrap: bool = False) -> QLabel:
    item = QLabel(text)
    if role:
        item.setProperty("role", role)
    item.setWordWrap(wrap)
    return item


class FittedText(QWidget):
    """Texte aligné à droite dont la police rétrécit pour toujours tenir en largeur."""

    clicked = Signal()

    def __init__(
        self,
        largest: int,
        smallest: int,
        bold: bool = False,
        elide: bool = False,
        align: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignRight,
    ) -> None:
        super().__init__()
        self._text, self._largest, self._smallest = "", largest, smallest
        self._bold, self._elide, self._align = bold, elide, align
        self._muted = False
        self._color = None
        self.setFixedHeight(round(largest * 1.4))

    def text(self) -> str:
        return self._text

    def set_text(self, text: str) -> None:
        if text != self._text:
            self._text = text
            self.setAccessibleName(text)
            self.update()

    def set_bold(self, bold: bool) -> None:
        self._bold = bold
        self.update()

    def set_color(self, color: str) -> None:
        self._color = color
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(120, self.height())

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.clicked.emit()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        area = self.rect().adjusted(12, 0, -12, 0)
        font = QFont(self.font())
        font.setWeight(QFont.Weight.DemiBold if self._bold else QFont.Weight.Normal)
        size = self._largest
        while True:
            font.setPixelSize(size)
            metrics = QFontMetricsF(font)
            if metrics.horizontalAdvance(self._text) <= area.width() or size <= self._smallest:
                break
            size -= 1
        text = self._text
        if self._elide:
            text = metrics.elidedText(text, Qt.TextElideMode.ElideLeft, area.width())
        elif metrics.horizontalAdvance(text) > area.width() > 0:
            size = max(6, int(size * area.width() / metrics.horizontalAdvance(text)))
            font.setPixelSize(size)
        painter.setFont(font)
        painter.setPen(self._color or self.palette().windowText().color())
        painter.drawText(area, self._align | Qt.AlignmentFlag.AlignVCenter, text)


class Flyout(QFrame):
    """Volet flottant refermé dès qu'on clique ailleurs."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName("flyout")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)

    def show_under(self, anchor: QWidget) -> None:
        self.adjustSize()
        position = anchor.mapToGlobal(QPoint(0, anchor.height() + 2))
        screen = anchor.screen().availableGeometry()
        position.setX(max(screen.left(), min(position.x(), screen.right() - self.width())))
        position.setY(max(screen.top(), min(position.y(), screen.bottom() - self.height())))
        self.move(position)
        self.show()
