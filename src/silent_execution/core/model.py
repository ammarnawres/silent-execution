"""Objets du domaine : fichiers fictifs, profil navigateur fictif et événements du journal."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class SimulationError(Exception):
    """Erreur métier du simulateur."""


class UnknownFileError(SimulationError):
    """L'identifiant demandé n'existe pas dans le registre en mémoire."""


class RestoreDeniedError(SimulationError):
    """Une restauration a été demandée sans l'autorisation remise au dashboard."""


class FileState(StrEnum):
    AVAILABLE = "disponible"
    BLOCKED = "bloqué"


class Category(StrEnum):
    CREDENTIALS = "identifiants"
    COOKIES = "cookies"
    HISTORY = "historique"


class Action(StrEnum):
    SESSION = "OUVERTURE"
    SCENARIO_START = "DEBUT_SCENARIO"
    PROFILE_READ = "LECTURE_PROFIL"
    BLOCK = "BLOCAGE"
    SCENARIO_END = "FIN_INCIDENT"
    RESTORE = "RESTAURATION"
    EXPORT = "EXPORT"


class Outcome(StrEnum):
    SUCCESS = "réussi"
    NO_CHANGE = "sans effet"
    MISSING = "catégorie absente"
    DENIED = "refusé"
    INFO = "information"


class Source(StrEnum):
    CALCULATOR = "calculatrice"
    DASHBOARD = "dashboard"
    SYSTEM = "système"


@dataclass(frozen=True, slots=True)
class FictionalFile:
    """Description d'un fichier inventé. Ce n'est jamais un chemin du disque."""

    file_id: str
    name: str
    kind: str
    size_kb: int


@dataclass(frozen=True, slots=True)
class BrowserProfile:
    """Profil navigateur inventé.

    Une catégorie absente du dictionnaire est *absente* du profil. Une catégorie présente
    avec un tuple vide existe mais ne contient aucune entrée : les deux cas sont distingués.
    """

    owner: str
    entries: Mapping[Category, tuple[str, ...]]

    def has(self, category: Category) -> bool:
        return category in self.entries

    def count(self, category: Category) -> int:
        return len(self.entries.get(category, ()))


@dataclass(frozen=True, slots=True)
class AuditEvent:
    """Ligne immuable du journal. ``digest`` dépend de tous les champs et de ``previous``."""

    seq: int
    timestamp: datetime
    session: str
    source: Source
    action: Action
    target: str
    outcome: Outcome
    before: str
    after: str
    unavailable_before: int
    unavailable_after: int
    entries: int | None
    detail: str
    previous: str
    digest: str = field(default="")

    @property
    def changed_state(self) -> bool:
        return self.before != self.after
