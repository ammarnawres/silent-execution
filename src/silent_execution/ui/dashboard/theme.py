"""Couleurs et feuille de style du dashboard, en version sombre et claire."""

from __future__ import annotations

from dataclasses import dataclass

from .. import icons


@dataclass(frozen=True, slots=True)
class Theme:
    page: str
    side: str
    card: str
    raised: str
    line: str
    text: str
    muted: str
    accent: str
    on_accent: str
    series: str
    good: str
    warning: str
    critical: str


DARK = Theme(
    page="#0e141b",
    side="#0a0f15",
    card="#151d27",
    raised="#1e2936",
    line="#2a3746",
    text="#eef3f8",
    muted="#9db0c3",
    accent="#4c9df0",
    on_accent="#04111f",
    series="#338ced",
    good="#35c759",
    warning="#fbb315",
    critical="#ff6b6b",
)
LIGHT = Theme(
    page="#eef2f6",
    side="#ffffff",
    card="#ffffff",
    raised="#e9eff5",
    line="#d3dce5",
    text="#14202b",
    muted="#51606f",
    accent="#1b64be",
    on_accent="#ffffff",
    series="#257de0",
    good="#0b7a1c",
    warning="#8a5a00",
    critical="#c02a2b",
)


def stylesheet(t: Theme) -> str:
    return f"""
    * {{ font-family: "Segoe UI"; font-size: 14px; color: {t.text}; }}
    #dashboard, #canvas, QScrollArea {{ background: {t.page}; border: none; }}
    #side {{ background: {t.side}; border-right: 1px solid {t.line}; }}
    QLabel {{ background: transparent; }}
    QLabel[role="brand"] {{ font-size: 17px; font-weight: 700; }}
    QLabel[role="title"] {{ font-size: 24px; font-weight: 600; }}
    QLabel[role="heading"] {{ font-size: 16px; font-weight: 600; }}
    QLabel[role="muted"] {{ color: {t.muted}; }}
    QLabel[role="kpi"] {{ font-size: 30px; font-weight: 600; }}
    QLabel[role="glyph"] {{ font-family: "{icons.icon_family()}"; font-size: 22px; }}
    QLabel[tone="good"] {{ color: {t.good}; }}
    QLabel[tone="warning"] {{ color: {t.warning}; }}
    QLabel[tone="critical"] {{ color: {t.critical}; }}
    QFrame[role="card"] {{ background: {t.card}; border: 1px solid {t.line};
        border-radius: 8px; }}
    QFrame[role="card"][selected="true"] {{ border: 2px solid {t.accent}; }}
    QPushButton {{ background: {t.raised}; border: 1px solid {t.line}; border-radius: 6px;
        padding: 8px 14px; font-weight: 600; }}
    QPushButton:hover {{ border-color: {t.accent}; }}
    QPushButton:pressed {{ background: {t.line}; }}
    QPushButton:focus {{ border: 1px solid {t.text}; outline: none; }}
    QPushButton:disabled {{ color: {t.muted}; background: transparent; }}
    QPushButton[role="primary"] {{ background: {t.accent}; color: {t.on_accent};
        border-color: {t.accent}; }}
    QPushButton[role="primary"]:hover {{ border-color: {t.text}; }}
    QPushButton[role="primary"]:disabled {{ background: {t.raised}; color: {t.muted};
        border-color: {t.line}; }}
    QPushButton[role="nav"] {{ text-align: left; background: transparent; border: none;
        padding: 10px 12px; font-weight: 500; }}
    QPushButton[role="nav"]:hover {{ background: {t.raised}; }}
    QPushButton[role="nav"]:checked {{ background: {t.raised}; font-weight: 700;
        border-left: 3px solid {t.accent}; border-radius: 0; }}
    QLineEdit, QComboBox, QSpinBox {{ background: {t.page}; border: 1px solid {t.line};
        border-radius: 6px; padding: 6px 10px; min-height: 20px;
        selection-background-color: {t.accent}; selection-color: {t.on_accent}; }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border-color: {t.accent}; }}
    QComboBox::drop-down {{ border: none; width: 24px; }}
    QComboBox::down-arrow {{ image: url("{icons.CHEVRON}"); width: 12px; height: 12px; }}
    QComboBox QAbstractItemView {{ background: {t.card}; border: 1px solid {t.line};
        selection-background-color: {t.accent}; selection-color: {t.on_accent}; }}
    QSpinBox::up-button, QSpinBox::down-button {{ border: none; background: transparent;
        width: 22px; }}
    QSpinBox::up-arrow {{ image: url("{icons.CHEVRON_UP}"); width: 10px; height: 10px; }}
    QSpinBox::down-arrow {{ image: url("{icons.CHEVRON}"); width: 10px; height: 10px; }}
    QCheckBox {{ background: transparent; spacing: 8px; }}
    QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {t.muted};
        border-radius: 3px; background: {t.page}; }}
    QCheckBox::indicator:checked {{ image: url("{icons.TICK}"); border-color: {t.accent}; }}
    QTableWidget {{ background: {t.card}; alternate-background-color: {t.page};
        border: 1px solid {t.line}; border-radius: 6px; gridline-color: transparent;
        selection-background-color: {t.raised}; selection-color: {t.text}; outline: none; }}
    QTableWidget::item {{ padding: 4px 8px; border: none; }}
    QHeaderView {{ background: {t.raised}; }}
    QHeaderView::section {{ background: {t.raised}; color: {t.muted}; border: none;
        padding: 8px; font-weight: 600; }}
    QTableCornerButton::section {{ background: {t.raised}; border: none; }}
    QProgressBar {{ background: {t.raised}; border: none; border-radius: 3px; max-height: 6px; }}
    QProgressBar::chunk {{ background: {t.accent}; border-radius: 3px; }}
    QSlider::groove:horizontal {{ height: 4px; background: {t.line}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ width: 16px; margin: -6px 0; border-radius: 8px;
        background: {t.accent}; }}
    QScrollBar:vertical {{ width: 10px; background: transparent; }}
    QScrollBar:horizontal {{ height: 10px; background: transparent; }}
    QScrollBar::handle {{ background: {t.line}; border-radius: 5px; min-height: 28px;
        min-width: 28px; }}
    QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
        width: 0; height: 0; background: transparent; }}
    QToolTip {{ background: {t.raised}; color: {t.text}; border: 1px solid {t.line}; }}
    QDialog, QMessageBox {{ background: {t.card}; }}
    """
