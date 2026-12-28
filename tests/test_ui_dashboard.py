import json

import pytest
from PySide6.QtWidgets import QPushButton

from conftest import wait_until
from silent_execution.core.model import Action, Category, Outcome, Source
from silent_execution.core.scenarios import CLINIC, F01, UNSEEN
from silent_execution.ui.dashboard import window as dashboard_window
from silent_execution.ui.dashboard.pages import PAGES

OVERVIEW, SCENARIOS, RESTORE, FORENSICS, TEST_F01, REPORT = range(6)


@pytest.fixture
def board(app):
    app.dashboard.show()
    return app.dashboard


def open_page(board, index):
    board.show_page(index)
    return board.pages[index]


def column(table, index):
    return [table.item(r, index).text() for r in range(table.rowCount())]


def play_to_end(board):
    board._player.setInterval(1)
    board.play()
    assert wait_until(lambda: not board.playing)
    board.refresh()


def test_f01_guided_test(board):
    page = open_page(board, TEST_F01)
    page.next.click()
    values = []
    for _ in range(3):
        page.next.click()
        board.refresh()
        values.append([k.value.text() for k in page.steps])
    assert values[-1] == ["0", "1", "1", "0"]
    assert "conformes" in page.guide.text() and page.next.isHidden()
    assert "2 tentative(s) de blocage, 1 blocage effectif" in page.answers[1].text()
    assert "événement n°" in page.answers[2].text()


def test_f01_one_click_and_extra_attempts(board):
    page = open_page(board, TEST_F01)
    page.auto.click()
    board.refresh()
    assert [k.value.text() for k in page.steps] == ["0", "1", "1", "0"]
    board.engine.run(Source.DASHBOARD)
    board.refresh()
    assert "nouvelle épreuve" in page.guide.text()


def test_overview_follows_the_incident(board):
    page = open_page(board, OVERVIEW)
    assert page.situation_title.text() == "Aucun incident"
    board.load(CLINIC)
    play_to_end(board)
    assert [k.value.text() for k in page.kpis] == ["8", "4", "4", "4"]
    assert page.line.values == [0, 1, 2, 2, 3, 4, 4]
    board.restore_all()
    board.refresh()
    assert page.situation_title.text() == "Incident résolu"


def test_scenarios_show_missing_category_and_counters(board):
    page = open_page(board, SCENARIOS)
    board.load(UNSEEN)
    play_to_end(board)
    assert column(page.readings, 1) == ["lue", "absente", "lue"]
    assert column(page.readings, 2) == ["4", "0", "7"]
    assert column(page.counters, 2) == ["0", "3"]
    board.restore_all()
    board.refresh()
    assert column(page.counters, 3) == ["3", "0"] and column(page.counters, 2) == ["0", "3"]


def test_custom_scenario(board):
    page = open_page(board, SCENARIOS)
    page.count.setValue(2)
    page.repeats.setValue(3)
    page.categories[Category.HISTORY][0].setChecked(False)
    page._load_custom()
    assert board.engine.scenario.key == "PERSO"
    for _ in range(3 + 2 + 3):
        page.step.click()
    board.refresh()
    assert column(page.readings, 1) == ["lue", "absente", "absente"]
    assert board.engine.registry.unavailable == 2 and not board.engine.status.running


def test_individual_restore(board):
    page = open_page(board, RESTORE)
    board.load(CLINIC)
    play_to_end(board)
    buttons = [page.table.cellWidget(r, 6) for r in range(8)]
    assert [b.isEnabled() for b in buttons].count(True) == 4
    buttons[1].click()
    board.refresh()
    assert board.engine.registry.unavailable == 3
    assert column(page.proofs, 5).count("✓ état initial retrouvé") == 1


def test_restore_all_can_be_cancelled(board):
    board.load(F01)
    play_to_end(board)
    board.confirm = lambda *_: False
    board.restore_all()
    assert board.engine.registry.unavailable == 1
    assert not board.load(UNSEEN) and board.engine.scenario is F01


def test_forensic_filters_and_detail(board):
    page = open_page(board, FORENSICS)
    board.load(CLINIC)
    play_to_end(board)
    page.outcome.setCurrentIndex(page.outcome.findData(Outcome.NO_CHANGE))
    assert column(page.table, 5) == ["F02", "F03"]
    page.action.setCurrentIndex(page.action.findData(Action.RESTORE))
    assert page.table.rowCount() == 0
    page.action.setCurrentIndex(0)
    page.outcome.setCurrentIndex(0)
    page.search.setText("f05")
    assert page.table.rowCount() == 1
    page.table.selectRow(0)
    assert "Empreinte" in page.detail.text()
    page.search.clear()
    page.session.setCurrentIndex(page.session.findData("SIM-001"))
    assert set(column(page.table, 2)) == {"SIM-001"}
    assert "Chaîne intacte" in page.integrity.text()


def test_report_audit(board):
    page = open_page(board, REPORT)
    assert "attente" in page.verdict.text()
    board.load(F01)
    play_to_end(board)
    assert "fausse" in page.verdict.text()
    page.claim.setValue(1)
    assert "exacte" in page.verdict.text()


@pytest.mark.parametrize("kind", ["csv", "json", "html", "pdf"])
def test_exports(board, tmp_path, kind):
    board.load(F01)
    play_to_end(board)
    board.restore_all()
    path = tmp_path / f"export.{kind}"
    assert board.export_to(kind, path)
    content = path.read_bytes()
    assert content.startswith(
        {"csv": b"\xef\xbb\xbf", "json": b"{", "html": b"<!DOCTYPE", "pdf": b"%PDF"}[kind]
    )
    if kind == "json":
        assert json.loads(content)["evenements"]
    assert board.engine.journal.events[-1].action is Action.EXPORT


@pytest.mark.parametrize("kind", ["csv", "pdf"])
def test_failed_export_is_reported_and_not_logged(board, tmp_path, monkeypatch, kind):
    warnings = []
    monkeypatch.setattr(dashboard_window.QMessageBox, "warning", lambda *a: warnings.append(a))
    count = len(board.engine.journal)
    assert not board.export_to(kind, tmp_path / "absent" / f"x.{kind}")
    assert warnings and len(board.engine.journal) == count


def test_all_pages_render_in_both_themes(board):
    board.engine.run(Source.DASHBOARD)
    for _ in range(2):
        for index in range(len(PAGES)):
            open_page(board, index)
            assert not board.grab().isNull()
        board.toggle_theme()


def test_restore_buttons_exist_only_in_the_dashboard(app, board):
    app.engine.run(Source.DASHBOARD)
    open_page(board, RESTORE)

    def labels(window):
        return [b.text() + b.toolTip() for b in window.findChildren(QPushButton)]

    assert any("estaurer" in t for t in labels(board))
    assert not any("estaur" in t for t in labels(app.calculator))
