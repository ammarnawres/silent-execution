"""Version de Windows du poste, lue sans fichier ni registre."""

from __future__ import annotations

import sys


def windows_build() -> int | None:
    """Numéro de build de Windows, ou None sur un autre système."""
    read = getattr(sys, "getwindowsversion", None)
    return read().build if read else None
