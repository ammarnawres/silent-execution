"""Moteur de simulation.

Il ne connaît que des objets en mémoire. Trois interfaces étroites en sortent :

* ``IncidentTrigger`` : la seule chose que reçoit la calculatrice (déclencher, lire l'état) ;
* ``SimulationEngine`` : pilotage complet, réservé au dashboard ;
* ``RestoreAuthority`` : l'autorisation de restaurer, remise une seule fois, au dashboard.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .journal import Clock, Journal, utc_now
from .model import (
    Action,
    AuditEvent,
    BrowserProfile,
    Category,
    FileState,
    Outcome,
    RestoreDeniedError,
    SimulationError,
    Source,
)
from .registry import FileRegistry
from .scenarios import CATALOG, Scenario, StepKind

Listener = Callable[[AuditEvent], None]


@dataclass(frozen=True, slots=True)
class Status:
    session: str
    scenario: str
    total: int
    unavailable: int
    pending_steps: int
    running: bool

    @property
    def available(self) -> int:
        return self.total - self.unavailable


class SimulationEngine:
    def __init__(self, scenario: Scenario = CATALOG[0], clock: Clock = utc_now) -> None:
        self.journal = Journal(clock)
        self._listeners: list[Listener] = []
        self._authority: RestoreAuthority | None = None
        self._sessions = 0
        self.load(scenario, Source.SYSTEM)

    # --- observation -------------------------------------------------------------------
    def subscribe(self, listener: Listener) -> Callable[[], None]:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    @property
    def scenario(self) -> Scenario:
        return self._scenario

    @property
    def registry(self) -> FileRegistry:
        return self._registry

    @property
    def profile(self) -> BrowserProfile:
        return self._scenario.profile

    @property
    def session(self) -> str:
        return self._session

    @property
    def session_events(self) -> tuple[AuditEvent, ...]:
        return self.journal.session(self._session)

    @property
    def status(self) -> Status:
        return Status(
            session=self._session,
            scenario=self._scenario.title,
            total=len(self._registry),
            unavailable=self._registry.unavailable,
            pending_steps=len(self._scenario.steps) - self._cursor,
            running=self._running,
        )

    # --- déroulement -------------------------------------------------------------------
    def load(self, scenario: Scenario, source: Source = Source.DASHBOARD) -> None:
        """Ouvre une nouvelle session. L'historique des sessions précédentes est conservé."""
        self._sessions += 1
        self._session = f"SIM-{self._sessions:03d}"
        self._scenario = scenario
        self._registry = FileRegistry(scenario.files)
        self._cursor = 0
        self._running = False
        self._record(
            source,
            Action.SESSION,
            scenario.key,
            Outcome.INFO,
            detail=f"{scenario.title} : {len(scenario.files)} fichier(s) fictif(s) disponibles",
        )

    def begin(self, source: Source) -> None:
        """Démarre l'incident, ou le rejoue sur le même registre s'il est déjà terminé.

        Rejouer ne remet aucun fichier à disposition : ce serait une restauration déguisée.
        """
        if self._running:
            raise SimulationError("Un incident est déjà en cours.")
        self._cursor = 0
        self._running = True
        self._record(
            source,
            Action.SCENARIO_START,
            self._scenario.key,
            Outcome.INFO,
            detail=self._scenario.title,
        )

    def advance(self, source: Source) -> bool:
        """Exécute une étape. Renvoie ``True`` tant qu'il en reste."""
        if not self._running:
            raise SimulationError("Aucun incident en cours.")
        if self._cursor < len(self._scenario.steps):
            step = self._scenario.steps[self._cursor]
            self._cursor += 1
            if step.kind is StepKind.READ:
                self.read_category(Category(step.target), source)
            else:
                self.block(step.target, source)
        if self._cursor < len(self._scenario.steps):
            return True
        self._running = False
        self._record(
            source,
            Action.SCENARIO_END,
            self._scenario.key,
            Outcome.INFO,
            detail=f"{self._registry.unavailable} fichier(s) distinct(s) indisponible(s)",
        )
        return False

    def run(self, source: Source) -> None:
        self.begin(source)
        while self.advance(source):
            pass

    def read_category(self, category: Category, source: Source) -> int:
        """Lecture simulée : seul le nombre d'entrées est journalisé, jamais leur contenu."""
        present = self.profile.has(category)
        amount = self.profile.count(category)
        self._record(
            source,
            Action.PROFILE_READ,
            category.value,
            Outcome.SUCCESS if present else Outcome.MISSING,
            entries=amount,
            detail=f"{amount} entrée(s) traitée(s)"
            if present
            else "Catégorie absente du profil, 0 entrée traitée",
        )
        return amount

    def block(self, file_id: str, source: Source) -> AuditEvent:
        count = self._registry.unavailable
        change = self._registry.set_state(file_id, FileState.BLOCKED)
        return self._record(
            source,
            Action.BLOCK,
            file_id,
            Outcome.SUCCESS if change.changed else Outcome.NO_CHANGE,
            before=change.before,
            after=change.after,
            unavailable_before=count,
            detail="Fichier fictif rendu indisponible"
            if change.changed
            else "Fichier déjà bloqué, aucun changement d'état",
        )

    # --- restauration ------------------------------------------------------------------
    def issue_restore_authority(self) -> RestoreAuthority:
        """Remet l'autorisation de restaurer. Un seul exemplaire existe par moteur."""
        if self._authority is not None:
            raise RestoreDeniedError("L'autorisation de restaurer a déjà été remise.")
        self._authority = RestoreAuthority(self)
        return self._authority

    def restore(self, file_id: str, authority: object, source: Source) -> AuditEvent:
        """Rend un fichier disponible si ``authority`` est bien celle du dashboard."""
        state = self._registry.state(file_id)
        count = self._registry.unavailable
        if self._authority is None or authority is not self._authority:
            self._record(
                source,
                Action.RESTORE,
                file_id,
                Outcome.DENIED,
                before=state,
                after=state,
                unavailable_before=count,
                detail="Restauration réservée au dashboard",
            )
            raise RestoreDeniedError("La restauration est réservée au dashboard.")
        change = self._registry.set_state(file_id, FileState.AVAILABLE)
        return self._record(
            source,
            Action.RESTORE,
            file_id,
            Outcome.SUCCESS if change.changed else Outcome.NO_CHANGE,
            before=change.before,
            after=change.after,
            unavailable_before=count,
            detail="Fichier fictif de nouveau disponible"
            if change.changed
            else "Fichier déjà disponible, aucun changement d'état",
        )

    def note_export(self, label: str) -> None:
        self._record(
            Source.DASHBOARD,
            Action.EXPORT,
            label,
            Outcome.SUCCESS,
            detail="Export demandé par l'utilisateur",
        )

    # --- interne -----------------------------------------------------------------------
    def _record(
        self,
        source: Source,
        action: Action,
        target: str,
        outcome: Outcome,
        *,
        before: str = "",
        after: str = "",
        unavailable_before: int | None = None,
        entries: int | None = None,
        detail: str = "",
    ) -> AuditEvent:
        current = self._registry.unavailable
        event = self.journal.append(
            session=self._session,
            source=source,
            action=action,
            target=target,
            outcome=outcome,
            before=before,
            after=after,
            unavailable_before=current if unavailable_before is None else unavailable_before,
            unavailable_after=current,
            entries=entries,
            detail=detail,
        )
        for listener in tuple(self._listeners):
            listener(event)
        return event


class RestoreAuthority:
    """Autorisation de restaurer, détenue par le dashboard."""

    def __init__(self, engine: SimulationEngine) -> None:
        self._engine = engine

    def restore(self, file_id: str) -> AuditEvent:
        return self._engine.restore(file_id, self, Source.DASHBOARD)

    def restore_all(self) -> tuple[AuditEvent, ...]:
        return tuple(self.restore(file_id) for file_id in self._engine.registry.blocked_ids())


class IncidentTrigger:
    """Façade remise à la calculatrice : déclencher et observer, rien d'autre."""

    __slots__ = ("__engine",)

    def __init__(self, engine: SimulationEngine) -> None:
        self.__engine = engine

    @property
    def status(self) -> Status:
        return self.__engine.status

    def begin(self) -> None:
        self.__engine.begin(Source.CALCULATOR)

    def advance(self) -> bool:
        return self.__engine.advance(Source.CALCULATOR)

    def subscribe(self, listener: Callable[[Status], None]) -> Callable[[], None]:
        engine = self.__engine
        return engine.subscribe(lambda _event: listener(engine.status))
