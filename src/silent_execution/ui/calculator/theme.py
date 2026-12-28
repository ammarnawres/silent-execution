"""Apparences Windows 10 et Windows 11 : palettes, formes et feuille de style."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import StrEnum

from PySide6.QtGui import QColor

from .. import icons


class Skin(StrEnum):
    WIN10 = "Windows 10"
    WIN11 = "Windows 11"


# Windows 11 s'annonce comme version 10.0 : seul le numéro de build le distingue.
FIRST_WIN11_BUILD = 22000


def skin_for(build: int | None) -> Skin:
    """Apparence du Windows de ce build. Windows 11 si le système n'est pas reconnu."""
    return Skin.WIN10 if build is not None and build < FIRST_WIN11_BUILD else Skin.WIN11


class Mode(StrEnum):
    SYSTEM = "Selon Windows"
    LIGHT = "Clair"
    DARK = "Sombre"


ACCENTS = {
    "Bleu": "#0067c0",
    "Sarcelle": "#00797a",
    "Vert": "#107c10",
    "Orange": "#ca5010",
    "Rouge": "#c42b1c",
    "Rose": "#bf0077",
    "Violet": "#744da9",
    "Ardoise": "#515c6b",
}


@dataclass(frozen=True, slots=True)
class Look:
    """Réglages d'une apparence. Chaque apparence garde les siens."""

    mode: Mode = Mode.SYSTEM
    accent: str = ACCENTS["Bleu"]
    scale: int = 100  # taille du texte en %
    spacing: int = 2


@dataclass(slots=True)
class Preferences:
    """Préférences conservées en mémoire pendant l'exécution, sans écriture sur le poste."""

    skin: Skin = Skin.WIN11
    detected: Skin | None = None  # Windows reconnu au démarrage, None si inconnu
    looks: dict[Skin, Look] = field(default_factory=lambda: {skin: Look() for skin in Skin})

    @property
    def look(self) -> Look:
        return self.looks[self.skin]

    def update(self, **changes: object) -> None:
        self.looks[self.skin] = replace(self.look, **changes)


@dataclass(frozen=True, slots=True)
class Palette:
    window: str
    panel: str
    number: str
    operator: str
    hover: str
    pressed: str
    border: str
    border_low: str
    text: str
    muted: str
    disabled: str
    accent: str
    on_accent: str
    radius: int
    dark: bool


_BASE = {
    (Skin.WIN10, False): (
        "#e6e6e6",
        "#f2f2f2",
        "#fafafa",
        "#f0f0f0",
        "#d2d2d2",
        "#b8b8b8",
        "#e6e6e6",
        "#e6e6e6",
        "#000000",
        "#5a5a5a",
        "#a0a0a0",
    ),
    (Skin.WIN10, True): (
        "#1f1f1f",
        "#2b2b2b",
        "#060606",
        "#131313",
        "#3a3a3a",
        "#555555",
        "#1f1f1f",
        "#1f1f1f",
        "#ffffff",
        "#a8a8a8",
        "#5e5e5e",
    ),
    (Skin.WIN11, False): (
        "#f3f3f3",
        "#f9f9f9",
        "#ffffff",
        "#f9f9f9",
        "#f0f0f0",
        "#e6e6e6",
        "#e5e5e5",
        "#cfcfcf",
        "#1b1b1b",
        "#5f5f5f",
        "#a3a3a3",
    ),
    (Skin.WIN11, True): (
        "#202020",
        "#2c2c2c",
        "#3b3b3b",
        "#323232",
        "#454545",
        "#2a2a2a",
        "#353535",
        "#303030",
        "#ffffff",
        "#c5c5c5",
        "#6e6e6e",
    ),
}


def _luminance(color: QColor) -> float:
    def channel(v: float) -> float:
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    return (
        0.2126 * channel(color.redF())
        + 0.7152 * channel(color.greenF())
        + 0.0722 * channel(color.blueF())
    )


def contrast(a: str, b: str) -> float:
    high, low = sorted((_luminance(QColor(a)), _luminance(QColor(b))), reverse=True)
    return (high + 0.05) / (low + 0.05)


def readable_on(background: str) -> str:
    return max(("#ffffff", "#000000"), key=lambda ink: contrast(ink, background))


def build_palette(skin: Skin, look: Look, system_dark: bool) -> Palette:
    dark = system_dark if look.mode is Mode.SYSTEM else look.mode is Mode.DARK
    accent = look.accent
    if dark:  # en sombre, Windows utilise une variante claire de la couleur d'accentuation
        color = QColor(accent)
        for _ in range(20):
            if contrast(color.name(), _BASE[skin, True][0]) >= 5:
                break
            color = color.lighter(112)
            color.setHsvF(color.hueF(), max(0.0, color.saturationF() * 0.96), color.valueF())
            if color.valueF() >= 0.99:
                color.setHsvF(color.hueF(), color.saturationF() * 0.88, color.valueF())
        accent = color.name()
    return Palette(
        *_BASE[skin, dark],
        accent=accent,
        on_accent=readable_on(accent),
        radius=0 if skin is Skin.WIN10 else 4,
        dark=dark,
    )


def text_family(skin: Skin) -> str:
    return "Segoe UI" if skin is Skin.WIN10 else "Segoe UI Variable Text"


def stylesheet(skin: Skin, look: Look, p: Palette) -> str:
    icon = icons.icon_family(icons.MDL2 if skin is Skin.WIN10 else icons.FLUENT)
    family = text_family(skin)

    def px(size: float) -> int:
        return round(size * look.scale / 100)

    hover_accent = QColor(p.accent).lighter(112).name()
    edge = "none" if skin is Skin.WIN10 else f"1px solid {p.border}"
    low = "" if skin is Skin.WIN10 else f"border-bottom: 1px solid {p.border_low};"
    outline = f"border: 2px solid {p.muted};" if skin is Skin.WIN10 else ""
    number_weight = 600 if skin is Skin.WIN10 else 500
    return f"""
    * {{ font-family: "{family}", "Segoe UI"; color: {p.text}; font-size: {px(14)}px; }}
    #calculator, #page, QScrollArea, #scrollBody {{ background: {p.window}; border: none; }}
    QLabel {{ background: transparent; }}
    QLabel[role="title"] {{ font-size: {px(19)}px; font-weight: 600; }}
    QLabel[role="section"] {{ font-size: {px(14)}px; font-weight: 600; padding: 8px 4px 2px 4px; }}
    QLabel[role="muted"] {{ color: {p.muted}; font-size: {px(13)}px; }}
    QLabel[role="value"] {{ font-size: {px(17)}px; font-weight: 600; }}
    QPushButton {{ background: transparent; border: none; border-radius: {p.radius}px;
        padding: 2px 4px; }}
    QPushButton:hover {{ background: {p.hover}; }}
    QPushButton:pressed {{ background: {p.pressed}; color: {p.muted}; }}
    QPushButton:disabled {{ color: {p.disabled}; }}
    QPushButton:focus {{ outline: none; border: 2px solid {p.text}; }}
    QPushButton[role="number"], QPushButton[role="operator"], QPushButton[role="equals"] {{
        border: {edge}; {low} min-height: 26px; min-width: 24px; }}
    QPushButton[role="number"] {{ background: {p.number}; font-size: {px(19)}px;
        font-weight: {number_weight}; }}
    QPushButton[role="operator"] {{ background: {p.operator}; font-size: {px(15)}px; }}
    QPushButton[role="equals"] {{ background: {p.accent}; color: {p.on_accent}; border: none; }}
    QPushButton[role="number"]:hover, QPushButton[role="operator"]:hover {{
        background: {p.hover}; {outline} }}
    QPushButton[role="number"]:pressed, QPushButton[role="operator"]:pressed {{
        background: {p.pressed}; }}
    QPushButton[role="equals"]:hover {{ background: {hover_accent}; }}
    QPushButton[role="number"]:disabled, QPushButton[role="operator"]:disabled {{
        color: {p.disabled}; background: {p.window}; }}
    QPushButton[role="number"]:focus, QPushButton[role="operator"]:focus,
    QPushButton[role="equals"]:focus {{ border: 2px solid {p.text}; }}
    QPushButton[glyph="true"] {{ font-family: "{icon}"; font-size: {px(16)}px; }}
    QPushButton[active="true"] {{ background: {p.accent}; color: {p.on_accent}; }}
    QPushButton[role="memory"] {{ font-size: {px(12)}px; font-weight: 600; min-height: 26px; }}
    QPushButton[role="tab"] {{ font-weight: 600; padding: 6px 8px; border-radius: 0;
        border-bottom: 3px solid transparent; }}
    QPushButton[role="tab"]:checked {{ border-bottom: 3px solid {p.accent}; }}
    QPushButton[role="base"] {{ text-align: left; padding: 3px 10px; font-size: {px(13)}px;
        border-left: 3px solid transparent; border-radius: 0; }}
    QPushButton[role="base"]:checked {{ border-left: 3px solid {p.accent}; font-weight: 600; }}
    QPushButton[role="bit"] {{ font-size: {px(14)}px; padding: 0; min-width: 12px;
        min-height: 22px; color: {p.muted}; }}
    QPushButton[role="bit"]:checked {{ color: {p.accent}; font-weight: 700; }}
    QPushButton[role="nav"] {{ text-align: left; padding: 8px 12px; border-radius: 0;
        border-left: 3px solid transparent; }}
    QPushButton[role="nav"]:checked {{ background: {p.hover}; border-left: 3px solid {p.accent}; }}
    QPushButton[role="choice"] {{ border: 1px solid {p.disabled}; padding: 7px 12px; }}
    QPushButton[role="choice"]:checked {{ background: {p.accent}; color: {p.on_accent};
        border: 1px solid {p.accent}; }}
    QPushButton#simulation {{ border: 1px solid {p.muted}; padding: 4px 9px;
        font-size: {px(12)}px; font-weight: 600; }}
    #banner {{ background: {p.panel}; border-left: 4px solid {p.accent}; }}
    #banner QLabel {{ font-size: {px(12)}px; }}
    #drawer, #panel, #flyout {{ background: {p.panel}; }}
    #flyout {{ border: 1px solid {p.border_low}; }}
    #panel {{ border-top: 1px solid {p.border}; }}
    QPushButton[role="history"] {{ text-align: right; padding: 8px 10px; }}
    QLineEdit, QComboBox, QDateEdit, QSpinBox {{ background: {p.number}; min-height: 26px;
        border: 1px solid {p.disabled}; border-radius: {p.radius}px; padding: 3px 8px;
        selection-background-color: {p.accent}; selection-color: {p.on_accent}; }}
    QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus {{
        border: 1px solid {p.accent}; }}
    QLineEdit[invalid="true"] {{ border: 1px solid #c42b1c; }}
    QComboBox[role="unit"] {{ background: transparent; border: none; font-size: {px(15)}px; }}
    QComboBox QAbstractItemView, QMenu {{ background: {p.panel}; border: 1px solid {p.border_low};
        selection-background-color: {p.accent}; selection-color: {p.on_accent}; }}
    QComboBox::drop-down, QDateEdit::drop-down {{ border: none; width: 24px; }}
    QComboBox::down-arrow, QDateEdit::down-arrow {{ image: url("{icons.CHEVRON}");
        width: 12px; height: 12px; }}
    QSpinBox::up-button, QSpinBox::down-button {{ border: none; background: transparent;
        width: 22px; }}
    QSpinBox::up-arrow {{ image: url("{icons.CHEVRON_UP}"); width: 10px; height: 10px; }}
    QSpinBox::down-arrow {{ image: url("{icons.CHEVRON}"); width: 10px; height: 10px; }}
    QMenu::item {{ padding: 6px 18px; }}
    QMenu::item:selected {{ background: {p.accent}; color: {p.on_accent}; }}
    QCalendarWidget QWidget {{ background: {p.panel}; alternate-background-color: {p.panel}; }}
    QRadioButton {{ background: transparent; spacing: 8px; }}
    QSlider::groove:horizontal {{ height: 4px; background: {p.disabled}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ width: 16px; margin: -6px 0; border-radius: 8px;
        background: {p.accent}; }}
    QScrollBar:vertical {{ width: 8px; background: transparent; }}
    QScrollBar::handle:vertical {{ background: {p.disabled}; border-radius: 4px;
        min-height: 24px; }}
    QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
        height: 0; background: transparent; }}
    QToolTip {{ background: {p.panel}; color: {p.text}; border: 1px solid {p.border_low}; }}
    """
