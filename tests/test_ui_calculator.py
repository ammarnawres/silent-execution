import sys

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton

from conftest import wait_until
from silent_execution.__main__ import initial_preferences
from silent_execution.calculator.engine import Base, ShiftMode, Word
from silent_execution.core.engine import IncidentTrigger, SimulationEngine
from silent_execution.core.scenarios import F01
from silent_execution.infrastructure.host import windows_build
from silent_execution.ui.calculator.theme import (
    ACCENTS,
    Look,
    Mode,
    Preferences,
    Skin,
    build_palette,
    contrast,
)
from silent_execution.ui.calculator.window import CalculatorWindow

KEY = Qt.Key
CTRL = Qt.KeyboardModifier.ControlModifier
ALT = Qt.KeyboardModifier.AltModifier


@pytest.fixture
def window(app):
    app.calculator.show()
    return app.calculator


def click(item):
    QTest.mouseClick(item, Qt.MouseButton.LeftButton)


def shown(window):
    return window.keypad.result.text().replace("\u202f", " ")


def test_every_standard_key_by_mouse(window):
    keys = window.keypad.keys
    for name in ("7", "8", "Séparateur décimal", "5", "Multiplier par", "2", "Est égal à"):
        click(keys[name])
    assert shown(window) == "157" and window.keypad.expression.text() == "78,5 × 2 ="
    for name, expected in (
        ("Racine carrée", "12,52996408614167"),
        ("Carré", "157"),
        ("Positif ou négatif", "-157"),
        ("Effacer", "0"),
    ):
        click(keys[name])
        assert shown(window) == expected
    for name in ("4", "Inverse", "Plus", "5", "0", "Pourcentage", "Est égal à"):
        click(keys[name])
    assert shown(window) == "0,375"


def test_keyboard(window):
    QTest.keyClicks(window, "12,5+7,5")
    QTest.keyClick(window, KEY.Key_Return)
    assert shown(window) == "20"
    QTest.keyClick(window, KEY.Key_M, CTRL)
    QTest.keyClick(window, KEY.Key_Escape)
    QTest.keyClicks(window, "45")
    QTest.keyClick(window, KEY.Key_Backspace)
    QTest.keyClicks(window, "*")
    QTest.keyClick(window, KEY.Key_R, CTRL)
    QTest.keyClicks(window, "=")
    assert shown(window) == "80"
    QTest.keyClick(window, KEY.Key_2, ALT)
    assert window.title.text() == "Scientifique"


def test_copy_and_paste(window):
    before = QGuiApplication.clipboard().text()
    try:
        QTest.keyClicks(window, "1234,5")
        QTest.keyClick(window, KEY.Key_C, CTRL)
        assert QGuiApplication.clipboard().text() == "1234,5"
        QTest.keyClick(window, KEY.Key_Escape)
        QTest.keyClick(window, KEY.Key_V, CTRL)
        assert shown(window) == "1 234,5"
    finally:
        QGuiApplication.clipboard().setText(before)


def test_scientific_page(window):
    window.show_page("scientific")
    page = window.keypad
    keys = page.keys
    for name in ("Parenthèse ouvrante", "3", "Plus", "4", "Parenthèse fermante"):
        click(keys[name])
    click(keys["dual:square:cube"])
    assert shown(window) == "49"
    click(keys["Fonctions secondaires"])
    click(keys["Effacer"])
    click(keys["2"])
    click(keys["dual:square:cube"])
    assert shown(window) == "8" and keys["dual:square:cube"].text() == "x³"
    click(keys["Effacer"])
    QTest.keyClicks(window, "30")
    click(page.trig_keys["sin"])
    assert shown(window) == "0,5"
    page.trig_toggle("second")
    click(page.trig_keys["sin"])
    assert shown(window) == "30"
    click(page.angle)
    assert page.angle.text() == "RAD"
    click(page.notation)
    assert shown(window) == "3,e+1"


def test_programmer_page(window):
    window.show_page("programmer")
    page = window.keypad
    assert not page.keys["A"].isEnabled()
    QTest.keyClicks(window, "255")
    click(page.bases[Base.HEX])
    assert shown(window) == "FF" and page.keys["A"].isEnabled()
    click(page.word_button)
    assert page.calc.word is Word.DWORD
    QTest.keyClick(window, KEY.Key_F4)
    assert page.calc.word is Word.BYTE and not page.bit_keys[8].isEnabled()
    click(page.bit_button)
    click(page.bit_keys[0])
    assert shown(window) == "FE"
    page.shift_choices[ShiftMode.ROTATE].click()
    page.press_key("<")
    assert shown(window) == "FD"
    names = [a.text() for a in page.bitwise_menu().actions()]
    assert names == ["AND", "OR", "NOT", "NAND", "NOR", "XOR"]
    page.bitwise_menu().actions()[2].trigger()
    assert shown(window) == "2"


def test_history_and_memory_panel(window):
    window.resize(900, 600)
    QTest.qWait(10)
    assert window.panel.isVisible() and window.history_button.isHidden()
    QTest.keyClicks(window, "6*7=")
    QTest.keyClick(window, KEY.Key_Escape)
    QTest.qWait(10)
    entry = next(b for b in window.panel.body.findChildren(QPushButton) if "42" in b.text())
    click(entry)
    assert shown(window) == "42"
    window.keypad.calc.memory_store()
    window._open_memory()

    def visible_buttons():
        return [b.text() for b in window.panel.body.findChildren(QPushButton) if b.isVisible()]

    assert wait_until(lambda: visible_buttons() == ["42", "MC", "M+", "M−"]), visible_buttons()
    window.resize(350, 570)
    QTest.qWait(10)
    window.show_page("standard")
    assert window.panel.isHidden()
    click(window.history_button)
    assert window.panel.isVisible()


@pytest.mark.parametrize("skin", Skin)
@pytest.mark.parametrize("mode", [Mode.LIGHT, Mode.DARK])
def test_every_page_renders_in_every_appearance(window, skin, mode):
    window.set_skin(skin)
    window.customize(mode=mode)
    for key in window.pages:
        window.show_page(key)
        assert not window.grab().isNull()


def test_each_interface_keeps_its_own_settings(window):
    window.set_skin(Skin.WIN10)
    window.settings.modes[Mode.DARK].click()
    window.settings.swatches[ACCENTS["Vert"]].click()
    window.settings.spacing.setValue(6)
    window.settings.scale.setValue(120)
    window.settings.skins[Skin.WIN11].click()
    assert window.preferences.look == Look()
    window.settings.skins[Skin.WIN10].click()
    assert window.preferences.look == Look(Mode.DARK, ACCENTS["Vert"], 120, 6)
    assert window.settings.scale.value() == 120
    window.reset_look()
    assert window.preferences.look == Look()


@pytest.mark.parametrize("skin", Skin)
@pytest.mark.parametrize("dark", [False, True])
@pytest.mark.parametrize("accent", ACCENTS.values(), ids=ACCENTS)
def test_text_stays_readable(qt, skin, dark, accent):
    p = build_palette(skin, Look(accent=accent), dark)
    for surface in (p.window, p.number, p.operator, p.panel):
        assert contrast(p.text, surface) >= 7
        assert contrast(p.muted, surface) >= 4.5
    assert contrast(p.on_accent, p.accent) >= 4.5


def test_compact_mode(window):
    click(window.pin_button)
    assert window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
    assert not window.keypad.memory_bar.isVisible()
    QTest.keyClicks(window, "2+2=")
    assert shown(window) == "4"
    click(window.pin_button)
    assert not window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
    assert window.keypad.memory_bar.isVisible()


def test_converter_page(window):
    window.show_page("temperature")
    page = window.pages["temperature"][1]
    QTest.keyClicks(window, "100")
    assert [r.text() for r in page.readouts] == ["100 °C", "212 °F"]
    click(page.readouts[1])
    QTest.keyClicks(window, "32")
    assert [r.text() for r in page.readouts] == ["0 °C", "32 °F"]
    QTest.keyClicks(window, "-")
    assert page.readouts[1].text() == "-32 °F"
    window.show_page("currency")
    assert "fictifs" in window.pages["currency"][1].about.text()


def test_date_page(window):
    page = window.pages["date"][1]
    page.end.setDate(page.start.date().addDays(10))
    assert page.gap_text.text() == "1 semaine, 3 jours" and page.gap_days.text() == "10 jours"
    page.amounts["Années"].setValue(999)
    page.operation.setCurrentIndex(1)
    assert page.shift_text.text()


def test_graph_page(window):
    window.show_page("graphing")
    page = window.pages["graphing"][1]
    page.rows[0].input.setText("a x^2 - 4")
    assert list(page.sliders) == ["a"]
    page.sliders["a"].setValue(40)
    page._analyze()
    assert "Zéros : -1  1" in page.study.text()
    page.rows[0].input.setText("x +")
    assert page.rows[0].input.property("invalid") == "true" and not page.canvas.curves
    page.rows[0].input.setText("x^2+y^2<9")
    assert len(page.canvas._paths) == 2
    before = page.canvas.scale
    page.canvas.zoom(0.5)
    page.canvas.reset_view()
    assert page.canvas.scale == before
    for _ in range(10):
        page.add_row()
    assert len(page.rows) == page.MAX_EQUATIONS


def test_simulation_from_the_calculator(app, window):
    app.engine.load(F01)
    QTest.keyClicks(window, "0123456789+-*/=")
    assert app.engine.registry.unavailable == 0  # aucune touche de calcul ne déclenche rien
    window._player.setInterval(1)
    click(window.simulation_button)
    assert not window.simulation_button.isEnabled()
    assert wait_until(lambda: not app.engine.status.running)
    assert app.engine.registry.unavailable == 1
    assert window.banner.isVisible() and "SOC Dashboard" in window.banner_text.text()
    assert window.simulation_button.isEnabled()
    sources = {e.source.value for e in app.engine.session_events[1:]}
    assert sources == {"calculatrice"}


def test_closing_the_scenario_during_playback_is_safe(app, window):
    window.start_simulation()
    app.engine.load(F01)
    window._advance()
    assert not window._player.isActive() and not app.engine.status.running


def test_navigation_drawer(window):
    click(window.menu_button)
    assert window.drawer.isVisible()
    click(window.nav["length"])
    assert window.title.text() == "Longueur" and window.drawer.isHidden()
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=QPoint(200, 5))


@pytest.mark.parametrize(
    ("build", "expected"),
    [
        (10240, Skin.WIN10),
        (19045, Skin.WIN10),
        (21999, Skin.WIN10),
        (22000, Skin.WIN11),
        (26300, Skin.WIN11),
        (None, Skin.WIN11),
    ],
)
def test_interface_follows_the_windows_build(build, expected):
    prefs = initial_preferences("auto", build)
    assert prefs.skin is expected
    assert prefs.detected is (expected if build else None)


def test_interface_option_overrides_detection():
    assert initial_preferences("win10", 26300).skin is Skin.WIN10
    assert initial_preferences("win11", 19045).skin is Skin.WIN11


def test_detected_windows_is_shown_and_manual_choice_remains(qt):
    window = CalculatorWindow(
        IncidentTrigger(SimulationEngine()), initial_preferences("auto", 19045)
    )
    assert "Windows 10 détecté" in window.settings.hint.text()
    window.settings.skins[Skin.WIN11].click()
    assert window.preferences.skin is Skin.WIN11
    assert "Windows 10 détecté" in window.settings.hint.text()
    window.close()
    window.deleteLater()


def test_windows_build_matches_the_system():
    build = windows_build()
    assert build == (sys.getwindowsversion().build if sys.platform == "win32" else None)


def test_default_preferences_are_independent():
    first, second = Preferences(), Preferences()
    first.update(scale=130)
    assert second.look.scale == 100
