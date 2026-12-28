"""Journal d'audit en mémoire : ajout seul, événements immuables, chaînage SHA-256."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterable
from dataclasses import fields, replace
from datetime import UTC, datetime

from .model import Action, AuditEvent, Outcome, Source

GENESIS = "0" * 64
Clock = Callable[[], datetime]


def utc_now() -> datetime:
    return datetime.now(UTC)


def compute_digest(event: AuditEvent) -> str:
    content = {f.name: getattr(event, f.name) for f in fields(event) if f.name != "digest"}
    content["timestamp"] = event.timestamp.isoformat()
    raw = json.dumps(content, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def first_broken_link(events: Iterable[AuditEvent]) -> int | None:
    """Numéro du premier événement incohérent, ou ``None`` si la chaîne est intacte."""
    previous = GENESIS
    for expected, event in enumerate(events, start=1):
        if (
            event.seq != expected
            or event.previous != previous
            or event.digest != compute_digest(event)
        ):
            return event.seq
        previous = event.digest
    return None


class Journal:
    def __init__(self, clock: Clock = utc_now) -> None:
        self._clock = clock
        self._events: list[AuditEvent] = []

    def __len__(self) -> int:
        return len(self._events)

    @property
    def events(self) -> tuple[AuditEvent, ...]:
        return tuple(self._events)

    def session(self, session_id: str) -> tuple[AuditEvent, ...]:
        return tuple(e for e in self._events if e.session == session_id)

    def append(
        self,
        *,
        session: str,
        source: Source,
        action: Action,
        target: str,
        outcome: Outcome,
        before: str = "",
        after: str = "",
        unavailable_before: int = 0,
        unavailable_after: int = 0,
        entries: int | None = None,
        detail: str = "",
    ) -> AuditEvent:
        now = self._clock()
        if self._events:  # l'horloge du poste peut reculer, la chronologie jamais
            now = max(now, self._events[-1].timestamp)
        draft = AuditEvent(
            seq=len(self._events) + 1,
            timestamp=now,
            session=session,
            source=source,
            action=action,
            target=target,
            outcome=outcome,
            before=before,
            after=after,
            unavailable_before=unavailable_before,
            unavailable_after=unavailable_after,
            entries=entries,
            detail=detail,
            previous=self._events[-1].digest if self._events else GENESIS,
        )
        event = replace(draft, digest=compute_digest(draft))
        self._events.append(event)
        return event
