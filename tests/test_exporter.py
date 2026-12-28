import csv
import io
import json

from silent_execution.core.engine import SimulationEngine
from silent_execution.core.model import Source
from silent_execution.core.scenarios import F01
from silent_execution.infrastructure import exporter


def played():
    engine = SimulationEngine(F01)
    authority = engine.issue_restore_authority()
    engine.run(Source.CALCULATOR)
    authority.restore_all()
    return engine


def test_csv_contains_required_fields(tmp_path):
    events = played().journal.events
    path = tmp_path / "journal.csv"
    exporter.write_text(path, exporter.to_csv(events))
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    rows = list(csv.DictReader(io.StringIO(path.read_text("utf-8-sig")), delimiter=";"))
    assert len(rows) == len(events)
    blocks = [r for r in rows if r["action"] == "BLOCAGE"]
    assert [r["resultat"] for r in blocks] == ["réussi", "sans effet"]
    assert all(r["horodatage"] and r["identifiant"] for r in rows)


def test_json_is_valid():
    data = json.loads(exporter.to_json(played().journal.events))
    assert data["evenements"][-1]["action"] == "RESTAURATION"


def test_html_report_states_series_and_integrity():
    engine = played()
    html = exporter.to_html(engine.session_events, "<F01>", engine.journal.events)
    assert "0, 1, 1, 0" in html and "intacte" in html
    assert "&lt;F01&gt;" in html


def test_html_report_of_empty_session():
    assert "aucune" in exporter.to_html((), "vide", ())
