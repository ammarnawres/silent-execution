from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from silent_execution.core import forensics
from silent_execution.core.engine import IncidentTrigger, SimulationEngine
from silent_execution.core.journal import Journal, first_broken_link
from silent_execution.core.model import (
    Action,
    Category,
    FictionalFile,
    FileState,
    Outcome,
    RestoreDeniedError,
    SimulationError,
    Source,
    UnknownFileError,
)
from silent_execution.core.registry import FileRegistry
from silent_execution.core.scenarios import CATALOG, CLINIC, F01, SCHOOL, UNSEEN, build_custom


# --- F01, cas imposé par le cahier des charges (p. 5) -----------------------------------------
@pytest.fixture
def f01():
    engine = SimulationEngine(F01)
    authority = engine.issue_restore_authority()
    states = [engine.registry.state("F01")]
    engine.begin(Source.CALCULATOR)
    engine.advance(Source.CALCULATOR)
    states.append(engine.registry.state("F01"))
    engine.advance(Source.CALCULATOR)
    states.append(engine.registry.state("F01"))
    authority.restore("F01")
    states.append(engine.registry.state("F01"))
    return engine, states


def test_f01_states_and_counters(f01):
    engine, states = f01
    assert states == [
        FileState.AVAILABLE,
        FileState.BLOCKED,
        FileState.BLOCKED,
        FileState.AVAILABLE,
    ]
    assert forensics.unavailable_series(engine.session_events) == [0, 1, 1, 0]


def test_f01_attempts_are_not_changes(f01):
    m = forensics.compute_metrics(f01[0].session_events)
    assert (m.block_attempts, m.effective_blocks, m.ineffective_blocks) == (2, 1, 1)
    assert (m.transitions, m.distinct_files_changed, m.peak_unavailable) == (2, 1, 1)


def test_f01_restoration_is_proved_by_cited_events(f01):
    engine, _ = f01
    (proof,) = forensics.prove_files(engine.session_events)
    assert proof.restored and proof.initial == proof.final == FileState.AVAILABLE
    cited = {e.seq: e for e in engine.journal.events}
    assert cited[proof.block_events[0]].before == FileState.AVAILABLE
    assert cited[proof.restore_event].after == FileState.AVAILABLE


def test_report_claiming_two_files_is_refuted(f01):
    events = f01[0].session_events
    audit = forensics.audit_claim(events, 2)
    assert not audit.valid and audit.observed == 1 and audit.attempts == 2
    assert audit.files == ("F01",)
    assert forensics.audit_claim(events, 1).valid


# --- scénarios --------------------------------------------------------------------------------
@pytest.mark.parametrize("scenario", CATALOG, ids=lambda s: s.key)
def test_every_scenario_restores_to_initial_state(scenario):
    engine = SimulationEngine(scenario)
    authority = engine.issue_restore_authority()
    engine.run(Source.DASHBOARD)
    assert engine.registry.unavailable == len(
        {s.target for s in scenario.steps if s.kind == "blocage"}
    )
    authority.restore_all()
    assert engine.registry.unavailable == 0
    assert all(p.restored for p in forensics.prove_files(engine.session_events))
    assert first_broken_link(engine.journal.events) is None


def test_missing_category_is_reported_and_incident_continues():
    engine = SimulationEngine(UNSEEN)
    engine.run(Source.CALCULATOR)
    readings = {
        r.category: (r.status, r.entries)
        for r in forensics.category_readings(engine.session_events)
    }
    assert readings == {
        Category.CREDENTIALS: ("lue", 4),
        Category.COOKIES: ("absente", 0),
        Category.HISTORY: ("lue", 7),
    }
    assert engine.registry.unavailable == 3


def test_empty_category_differs_from_missing_one():
    scenario = build_custom(file_count=1, entries={Category.COOKIES: 0})
    engine = SimulationEngine(scenario)
    engine.run(Source.DASHBOARD)
    status = {r.category: r.status for r in forensics.category_readings(engine.session_events)}
    assert status == {
        Category.CREDENTIALS: "absente",
        Category.COOKIES: "lue",
        Category.HISTORY: "absente",
    }


def test_repeated_targets_in_clinic():
    engine = SimulationEngine(CLINIC)
    engine.run(Source.DASHBOARD)
    m = forensics.compute_metrics(engine.session_events)
    assert (m.block_attempts, m.effective_blocks, m.unavailable_now) == (6, 4, 4)


def test_custom_scenario_bounds():
    assert len(build_custom(file_count=3, entries={}, repeats=5).steps) == 3 + 3 + 5
    for bad in ({"file_count": 0}, {"file_count": 25}, {"file_count": 1, "repeats": -1}):
        with pytest.raises(SimulationError):
            build_custom(entries={}, **bad)
    with pytest.raises(SimulationError):
        build_custom(file_count=1, entries={Category.HISTORY: -1})


def test_scenario_cannot_target_unknown_file():
    with pytest.raises(SimulationError):
        replace(F01, files=())


def test_profile_content_never_reaches_the_journal():
    engine = SimulationEngine(SCHOOL)
    engine.run(Source.CALCULATOR)
    text = repr(engine.journal.events)
    for values in SCHOOL.profile.entries.values():
        assert not any(v in text for v in values)


# --- restauration réservée --------------------------------------------------------------------
def test_restore_without_authority_is_denied_and_logged():
    engine = SimulationEngine(F01)
    engine.run(Source.CALCULATOR)
    engine.issue_restore_authority()
    with pytest.raises(RestoreDeniedError):
        engine.restore("F01", object(), Source.CALCULATOR)
    assert engine.registry.state("F01") is FileState.BLOCKED
    assert engine.journal.events[-1].outcome is Outcome.DENIED
    assert forensics.compute_metrics(engine.session_events).effective_restores == 0


def test_none_is_not_an_authority():
    engine = SimulationEngine(F01)
    engine.run(Source.CALCULATOR)
    with pytest.raises(RestoreDeniedError):
        engine.restore("F01", None, Source.CALCULATOR)


def test_authority_is_issued_once():
    engine = SimulationEngine(F01)
    engine.issue_restore_authority()
    with pytest.raises(RestoreDeniedError):
        engine.issue_restore_authority()


def test_calculator_facade_exposes_no_restore():
    public = {n for n in dir(IncidentTrigger) if not n.startswith("_")}
    assert public == {"status", "begin", "advance", "subscribe"}


def test_replaying_from_calculator_does_not_restore():
    engine = SimulationEngine(F01)
    trigger = IncidentTrigger(engine)
    for _ in range(2):
        trigger.begin()
        while trigger.advance():
            assert trigger.status.running
        assert trigger.status.unavailable == 1
    m = forensics.compute_metrics(engine.session_events)
    assert (m.block_attempts, m.effective_blocks) == (4, 1)


def test_new_session_keeps_history():
    engine = SimulationEngine(F01)
    engine.run(Source.DASHBOARD)
    before = len(engine.journal)
    engine.load(SCHOOL)
    assert engine.session == "SIM-002" and len(engine.journal) == before + 1
    assert engine.registry.unavailable == 0 and len(engine.session_events) == 1


def test_illegal_sequences():
    engine = SimulationEngine(F01)
    with pytest.raises(SimulationError):
        engine.advance(Source.DASHBOARD)
    engine.begin(Source.DASHBOARD)
    with pytest.raises(SimulationError):
        engine.begin(Source.CALCULATOR)
    with pytest.raises(UnknownFileError):
        engine.block("F99", Source.DASHBOARD)


def test_registry_rejects_duplicates():
    item = FictionalFile("F01", "a", "b", 1)
    with pytest.raises(SimulationError):
        FileRegistry([item, item])


# --- journal ----------------------------------------------------------------------------------
def test_tampering_is_detected():
    engine = SimulationEngine(SCHOOL)
    engine.run(Source.DASHBOARD)
    events = list(engine.journal.events)
    assert first_broken_link(events) is None
    changed = events.copy()
    changed[4] = replace(events[4], target="F99")
    assert first_broken_link(changed) == 5
    assert first_broken_link(events[:3] + events[4:]) == 5
    assert first_broken_link([events[1], events[0], *events[2:]]) == 2


def test_chronology_survives_a_clock_going_backwards():
    base = datetime(2026, 1, 1, tzinfo=UTC)
    ticks = iter([base, base - timedelta(hours=1), base + timedelta(seconds=1)])
    journal = Journal(lambda: next(ticks))
    for _ in range(3):
        journal.append(
            session="S",
            source=Source.SYSTEM,
            action=Action.SESSION,
            target="x",
            outcome=Outcome.INFO,
        )
    stamps = [e.timestamp for e in journal.events]
    assert stamps == sorted(stamps)


def test_listeners_receive_events_and_can_leave():
    engine = SimulationEngine(F01)
    seen = []
    leave = engine.subscribe(seen.append)
    engine.block("F01", Source.DASHBOARD)
    leave()
    engine.block("F01", Source.DASHBOARD)
    assert [e.action for e in seen] == [Action.BLOCK]


def test_claim_without_any_attempt():
    audit = forensics.audit_claim((), 0)
    assert audit.valid and "aucune tentative" in audit.justification
