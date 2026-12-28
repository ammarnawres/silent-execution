"""Analyse forensique : tout est recalculé à partir du seul journal, jamais du registre."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .model import Action, AuditEvent, Category, FileState, Outcome

STATE_ACTIONS = (Action.BLOCK, Action.RESTORE)


@dataclass(frozen=True, slots=True)
class Metrics:
    block_attempts: int
    effective_blocks: int
    ineffective_blocks: int
    effective_restores: int
    transitions: int
    distinct_files_changed: int
    unavailable_now: int
    peak_unavailable: int


@dataclass(frozen=True, slots=True)
class FileProof:
    file_id: str
    initial: str
    final: str
    attempts: int
    transitions: int
    block_events: tuple[int, ...]
    restore_event: int | None

    @property
    def restored(self) -> bool:
        """Vrai si le fichier a quitté son état initial puis y est revenu."""
        return self.transitions > 0 and self.initial == self.final


@dataclass(frozen=True, slots=True)
class ClaimAudit:
    claimed: int
    observed: int
    attempts: int
    files: tuple[str, ...]
    valid: bool
    justification: str


@dataclass(frozen=True, slots=True)
class CategoryReading:
    category: Category
    status: str
    entries: int
    event: int | None


def state_events(events: Sequence[AuditEvent]) -> list[AuditEvent]:
    return [e for e in events if e.action in STATE_ACTIONS and e.outcome is not Outcome.DENIED]


def blocked_after(events: Sequence[AuditEvent]) -> set[str]:
    """Rejoue le journal et renvoie les identifiants bloqués à la fin."""
    blocked: set[str] = set()
    for event in state_events(events):
        if event.after == FileState.BLOCKED:
            blocked.add(event.target)
        else:
            blocked.discard(event.target)
    return blocked


def unavailable_series(events: Sequence[AuditEvent]) -> list[int]:
    """Fichiers distincts indisponibles : valeur initiale, puis après chaque événement d'état."""
    series, blocked = [0], set()
    for event in state_events(events):
        (blocked.add if event.after == FileState.BLOCKED else blocked.discard)(event.target)
        series.append(len(blocked))
    return series


def compute_metrics(events: Sequence[AuditEvent]) -> Metrics:
    relevant = state_events(events)
    blocks = [e for e in relevant if e.action is Action.BLOCK]
    effective = sum(e.changed_state for e in blocks)
    series = unavailable_series(events)
    return Metrics(
        block_attempts=len(blocks),
        effective_blocks=effective,
        ineffective_blocks=len(blocks) - effective,
        effective_restores=sum(e.changed_state for e in relevant if e.action is Action.RESTORE),
        transitions=sum(e.changed_state for e in relevant),
        distinct_files_changed=len({e.target for e in relevant if e.changed_state}),
        unavailable_now=series[-1],
        peak_unavailable=max(series),
    )


def prove_files(events: Sequence[AuditEvent]) -> list[FileProof]:
    """Pour chaque fichier touché, cite les événements qui expliquent son état final."""
    grouped: dict[str, list[AuditEvent]] = {}
    for event in state_events(events):
        grouped.setdefault(event.target, []).append(event)
    proofs = []
    for file_id, items in grouped.items():
        changed = [e for e in items if e.changed_state]
        restores = [e.seq for e in changed if e.action is Action.RESTORE]
        proofs.append(
            FileProof(
                file_id=file_id,
                initial=items[0].before,
                final=items[-1].after,
                attempts=sum(e.action is Action.BLOCK for e in items),
                transitions=len(changed),
                block_events=tuple(e.seq for e in changed if e.action is Action.BLOCK),
                restore_event=restores[-1] if restores else None,
            )
        )
    return proofs


def audit_claim(events: Sequence[AuditEvent], claimed: int) -> ClaimAudit:
    """Audite l'affirmation « les blocages ont rendu ``claimed`` fichiers indisponibles »."""
    blocks = [e for e in state_events(events) if e.action is Action.BLOCK]
    files = tuple(dict.fromkeys(e.target for e in blocks if e.changed_state))
    observed = len(files)
    lines = [
        f"Événement n° {e.seq} : {e.target}, {e.before} vers {e.after}, "
        + ("changement réel." if e.changed_state else "aucun changement.")
        for e in blocks
    ]
    if not blocks:
        lines.append("Le journal ne contient aucune tentative de blocage.")
    lines.append(
        f"{len(blocks)} tentative(s), {observed} fichier(s) distinct(s) réellement passé(s) "
        f"à l'état bloqué{' (' + ', '.join(files) + ')' if files else ''}."
    )
    valid = observed == claimed
    lines.append(
        f"L'affirmation « {claimed} fichier(s) indisponible(s) » est "
        + ("confirmée par le journal." if valid else "contredite par le journal.")
    )
    return ClaimAudit(claimed, observed, len(blocks), files, valid, "\n".join(lines))


def category_readings(events: Sequence[AuditEvent]) -> list[CategoryReading]:
    latest = {e.target: e for e in events if e.action is Action.PROFILE_READ}
    result = []
    for category in Category:
        event = latest.get(category.value)
        if event is None:
            result.append(CategoryReading(category, "non lue", 0, None))
        else:
            status = "absente" if event.outcome is Outcome.MISSING else "lue"
            result.append(CategoryReading(category, status, event.entries or 0, event.seq))
    return result
