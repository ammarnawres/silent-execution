"""Exports volontaires du journal et du rapport, vers un chemin choisi par l'utilisateur."""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Sequence
from datetime import datetime
from html import escape
from pathlib import Path

from ..core.forensics import category_readings, compute_metrics, prove_files, unavailable_series
from ..core.journal import first_broken_link
from ..core.model import AuditEvent

COLUMNS = (
    "numero",
    "horodatage",
    "session",
    "source",
    "action",
    "identifiant",
    "resultat",
    "etat_avant",
    "etat_apres",
    "indisponibles_avant",
    "indisponibles_apres",
    "entrees_traitees",
    "detail",
    "empreinte_precedente",
    "empreinte",
)


def local_time(moment: datetime) -> datetime:
    return moment.astimezone()


def _row(e: AuditEvent) -> tuple[object, ...]:
    return (
        e.seq,
        local_time(e.timestamp).isoformat(timespec="milliseconds"),
        e.session,
        e.source.value,
        e.action.value,
        e.target,
        e.outcome.value,
        str(e.before),
        str(e.after),
        e.unavailable_before,
        e.unavailable_after,
        "" if e.entries is None else e.entries,
        e.detail,
        e.previous,
        e.digest,
    )


def to_csv(events: Sequence[AuditEvent]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(COLUMNS)
    writer.writerows(_row(e) for e in events)
    return buffer.getvalue()


def to_json(events: Sequence[AuditEvent]) -> str:
    return json.dumps(
        {
            "application": "SILENT EXECUTION",
            "avertissement": "Données entièrement fictives",
            "evenements": [dict(zip(COLUMNS, _row(e), strict=True)) for e in events],
        },
        ensure_ascii=False,
        indent=2,
    )


def _table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    head = "".join(f'<th align="left" bgcolor="#e6ecf3">{escape(h)}</th>' for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in row) + "</tr>" for row in rows
    )
    return (
        f'<table width="100%" border="1" cellspacing="0" cellpadding="4" '
        f'style="border-collapse:collapse"><tr>{head}</tr>{body}</table>'
    )


def to_html(events: Sequence[AuditEvent], title: str, chain: Sequence[AuditEvent]) -> str:
    """Rapport d'une session. ``chain`` est le journal complet, requis pour l'intégrité."""
    m = compute_metrics(events)
    broken = first_broken_link(chain)
    integrity = "intacte" if broken is None else f"rompue à l'événement n° {broken}"
    counters = [
        (
            "Fichiers indisponibles (initial, puis après chaque tentative ou restauration)",
            ", ".join(map(str, unavailable_series(events))),
        ),
        ("Tentatives de blocage", m.block_attempts),
        ("Blocages effectifs", m.effective_blocks),
        ("Tentatives sans effet", m.ineffective_blocks),
        ("Restaurations effectives", m.effective_restores),
        ("Changements d'état réels", m.transitions),
        ("Fichiers distincts ayant changé d'état", m.distinct_files_changed),
        ("Fichiers indisponibles à la fin", m.unavailable_now),
    ]
    proofs = [
        (
            p.file_id,
            p.initial,
            p.final,
            p.attempts,
            p.transitions,
            ", ".join(f"n° {n}" for n in p.block_events) or "aucun",
            f"n° {p.restore_event}" if p.restore_event else "aucun",
            "oui" if p.restored else "non",
        )
        for p in prove_files(events)
    ]
    readings = [
        (r.category.value, r.status, r.entries, f"n° {r.event}" if r.event else "aucun")
        for r in category_readings(events)
    ]
    log = [
        (
            e.seq,
            local_time(e.timestamp).strftime("%H:%M:%S.%f")[:-3],
            e.source.value,
            e.action.value,
            e.target,
            e.outcome.value,
            f"{e.before} → {e.after}" if e.before else "",
            e.unavailable_after,
        )
        for e in events
    ]
    session = events[0].session if events else "aucune"
    date = local_time(events[0].timestamp).strftime("%d/%m/%Y") if events else ""
    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>{escape(title)}</title></head>
<body style="font-family:'Segoe UI',sans-serif;font-size:10pt;color:#17212b">
<h1>SILENT EXECUTION</h1>
<h2>Rapport d'incident : {escape(title)}</h2>
<p>Session {escape(session)}, {date}. Toutes les données sont fictives et restent en mémoire.
Chaîne du journal : {integrity}.</p>
<h3>Compteurs</h3>{_table(("Mesure", "Valeur"), counters)}
<h3>Lecture simulée du profil</h3>
{_table(("Catégorie", "Statut", "Entrées traitées", "Preuve"), readings)}
<h3>Preuves par fichier</h3>
{
        _table(
            (
                "Fichier",
                "État initial",
                "État final",
                "Tentatives",
                "Changements",
                "Blocage",
                "Restauration",
                "Retour à l'état initial",
            ),
            proofs,
        )
    }
<h3>Journal chronologique</h3>
{
        _table(
            ("N°", "Heure", "Source", "Action", "Identifiant", "Résultat", "État", "Indisponibles"),
            log,
        )
    }
</body></html>"""


def write_text(path: str | Path, content: str) -> None:
    """Écrit en UTF-8. Le CSV reçoit un BOM pour s'ouvrir correctement dans Excel."""
    target = Path(path)
    encoding = "utf-8-sig" if target.suffix.lower() == ".csv" else "utf-8"
    with target.open("w", encoding=encoding, newline="") as stream:
        stream.write(content)
