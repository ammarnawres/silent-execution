"""Glyphes des polices d'icônes fournies avec Windows 10 et 11 (mêmes codes dans les deux)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QFontDatabase

FLUENT = "Segoe Fluent Icons"
MDL2 = "Segoe MDL2 Assets"

ASSETS = (Path(__file__).parent / "assets").as_posix()
CHEVRON, CHEVRON_UP, TICK = (f"{ASSETS}/{n}.svg" for n in ("chevron", "chevron_up", "check"))

MENU, HISTORY, DELETE, SETTINGS = "\ue700", "\ue81c", "\ue74d", "\ue713"
PIN, UNPIN, CLOSE, BACK = "\ue840", "\ue77a", "\ue711", "\ue72b"
ADD, SUBTRACT, MULTIPLY, DIVIDE = "\ue948", "\ue949", "\ue947", "\ue94a"
ROOT, PERCENT, EQUALS, BACKSPACE = "\ue94b", "\ue94c", "\ue94e", "\ue94f"
ZOOM_IN, ZOOM_OUT, HOME, PLUS = "\ue8a3", "\ue71f", "\ue80f", "\ue710"
PLAY, RESTORE, SHIELD, DOCUMENT, SEARCH = "\ue768", "\ue777", "\uea18", "\ue8a5", "\ue721"
DASHBOARD, LIST, CHECK, EXPORT, LAB = "\uf246", "\uea37", "\ue73e", "\ue74e", "\ue9d9"
WARNING, INFO, LOCK, UNLOCK, NEXT = "\ue7ba", "\ue946", "\ue72e", "\ue785", "\ue893"
CALCULATOR, CALENDAR, CODE, CONTRAST = "\ue8ef", "\ue787", "\ue943", "\ue793"


def icon_family(preferred: str = FLUENT) -> str:
    """Police d'icônes disponible, en commençant par celle du style demandé."""
    families = set(QFontDatabase.families())
    for name in (preferred, FLUENT, MDL2):
        if name in families:
            return name
    return preferred
