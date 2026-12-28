"""Fenêtre principale de la calculatrice : navigation, volets, réglages et déclencheur."""

from __future__ import annotations

from typing import Protocol

from PySide6.QtCore import QEvent, QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QKeyEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QColorDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...calculator.converters import CATEGORIES
from .. import icons
from .keypads import KeypadPage, ProgrammerPage, ScientificPage, StandardPage
from .theme import ACCENTS, Look, Mode, Preferences, Skin, build_palette, readable_on, stylesheet
from .tools import ConverterPage, DatePage, GraphPage
from .widgets import button, label

STEP_MS = 350
PANEL_WIDTH = 300
DOCK_FROM = 620


class Trigger(Protocol):
    """Contrat minimal attendu par la calculatrice. Il ne prévoit aucune restauration."""

    def begin(self) -> None: ...
    def advance(self) -> bool: ...
    def subscribe(self, listener): ...  # noqa: ANN001, ANN201
    @property
    def status(self): ...  # noqa: ANN201


class SidePanel(QFrame):
    """Historique et mémoire."""

    def __init__(self, owner: CalculatorWindow) -> None:
        super().__init__(owner)
        self.setObjectName("panel")
        self.owner = owner
        column = QVBoxLayout(self)
        column.setContentsMargins(4, 4, 4, 4)
        tabs = QHBoxLayout()
        self.tabs = QButtonGroup(self)
        for i, name in enumerate(("Historique", "Mémoire")):
            item = button(name, lambda k=i: self.show_tab(k), role="tab", checkable=True)
            self.tabs.addButton(item, i)
            tabs.addWidget(item)
        tabs.addStretch(1)
        self.clear = button(icons.DELETE, self._clear, icon=True, tip="Tout effacer")
        self.clear.setFixedSize(34, 34)
        tabs.addWidget(self.clear)
        column.addLayout(tabs)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.body = QWidget()
        self.items = QVBoxLayout(self.body)
        self.items.setAlignment(Qt.AlignmentFlag.AlignTop)
        area.setWidget(self.body)
        area.setStyleSheet("background: transparent;")
        column.addWidget(area, 1)
        # Différé : une entrée ne doit pas être détruite pendant son propre clic.
        self._later = QTimer(self, singleShot=True, interval=0)
        self._later.timeout.connect(self.refresh)
        self.show_tab(0)

    def refresh_later(self) -> None:
        self._later.start()

    def show_tab(self, index: int) -> None:
        self.tabs.button(index).setChecked(True)
        self.refresh()

    def _clear(self) -> None:
        calc = self.owner.keypad.calc
        (calc.history if self.tabs.checkedId() == 0 else calc.memory).clear()
        self.owner.keypad.refresh()

    def refresh(self) -> None:
        while self.items.count():
            old = self.items.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        page = self.owner.keypad
        if page is None:
            return
        calc = page.calc
        history = self.tabs.checkedId() == 0
        self.clear.setVisible(bool(calc.history if history else calc.memory))
        if history:
            for i, item in enumerate(calc.history):
                text = f"{item.expression}\n{item.result}"
                entry = button(
                    text,
                    page.do(lambda k=i: calc.recall_history(k)),
                    role="history",
                    tip="Reprendre ce calcul",
                )
                self.items.addWidget(entry)
            if not calc.history:
                self.items.addWidget(label("Il n'y a pas encore d'historique.", wrap=True))
            return
        for i, value in enumerate(calc.memory):
            holder = QWidget()
            grid = QGridLayout(holder)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.addWidget(
                button(
                    calc.format(value),
                    page.do(lambda k=i: calc.memory_recall(k)),
                    role="history",
                    tip="Rappeler cette valeur",
                ),
                0,
                0,
                1,
                4,
            )
            grid.setColumnStretch(0, 1)
            for c, (text, action) in enumerate(
                (
                    ("MC", lambda k=i: calc.memory_clear(k)),
                    ("M+", lambda k=i: calc.memory_add(k)),
                    ("M−", lambda k=i: calc.memory_add(k, -1)),
                ),
                1,
            ):
                grid.addWidget(button(text, page.do(action), role="memory"), 1, c)
            self.items.addWidget(holder)
        if not calc.memory:
            self.items.addWidget(label("Il n'y a rien d'enregistré en mémoire.", wrap=True))


class SettingsPage(QScrollArea):
    """Personnalisation : chaque apparence garde son thème, sa couleur et ses tailles."""

    def __init__(self, owner: CalculatorWindow) -> None:
        super().__init__()
        self.owner = owner
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("scrollBody")
        self.setWidget(body)
        column = QVBoxLayout(body)
        column.setContentsMargins(14, 4, 14, 14)
        prefs = owner.preferences

        column.addWidget(label("Interface", "section"))
        self.skins = self._choices(column, list(Skin), prefs.skin, owner.set_skin)
        self.hint = label(role="muted", wrap=True)
        column.addWidget(self.hint)
        column.addWidget(label("Thème", "section"))
        self.modes = self._choices(
            column, list(Mode), prefs.look.mode, lambda m: owner.customize(mode=m)
        )
        column.addWidget(label("Couleur d'accentuation", "section"))
        swatches = QGridLayout()
        self.swatches = {}
        for i, (name, color) in enumerate(ACCENTS.items()):
            item = button("", lambda c=color: owner.customize(accent=c), tip=name)
            item.setFixedSize(34, 34)
            swatches.addWidget(item, i // 4, i % 4)
            self.swatches[color] = item
        swatches.setColumnStretch(4, 1)
        column.addLayout(swatches)
        column.addWidget(button("Autre couleur…", self._pick, role="choice"))
        self.scale = self._slider(column, "Taille du texte", 85, 130, "scale", "%")
        self.spacing = self._slider(column, "Espacement des touches", 0, 8, "spacing", "px")
        column.addWidget(button("Rétablir cette interface", owner.reset_look, role="choice"))
        column.addStretch(1)
        self.sync()

    def _choices(self, column, options, current, action) -> dict:  # noqa: ANN001
        row = QHBoxLayout()
        group = QButtonGroup(self)
        found = {}
        for option in options:
            item = button(option.value, lambda o=option: action(o), role="choice", checkable=True)
            item.setChecked(option is current)
            group.addButton(item)
            row.addWidget(item, 1)
            found[option] = item
        column.addLayout(row)
        return found

    def _slider(
        self,
        column,
        title: str,
        low: int,
        high: int,
        name: str,  # noqa: ANN001
        unit: str,
    ) -> QSlider:
        caption = label(role="section")
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setAccessibleName(title)
        slider.setRange(low, high)
        slider.valueChanged.connect(lambda v: caption.setText(f"{title} : {v} {unit}"))
        slider.setValue(getattr(self.owner.preferences.look, name))
        caption.setText(f"{title} : {slider.value()} {unit}")
        slider.valueChanged.connect(lambda v: self.owner.customize(**{name: v}))
        column.addWidget(caption)
        column.addWidget(slider)
        return slider

    def _pick(self) -> None:
        color = QColorDialog.getColor(
            self.owner.preferences.look.accent, self.owner, "Couleur d'accentuation"
        )
        if color.isValid():
            self.owner.customize(accent=color.name())

    def sync(self) -> None:
        prefs = self.owner.preferences
        self.skins[prefs.skin].setChecked(True)
        self.modes[prefs.look.mode].setChecked(True)
        found = f"{prefs.detected.value} détecté sur ce poste. " if prefs.detected else ""
        self.hint.setText(
            f"{found}Les réglages ci-dessous s'appliquent à l'interface "
            f"{prefs.skin.value} et durent le temps de la session."
        )
        for color, item in self.swatches.items():
            chosen = color == prefs.look.accent
            item.setText("✓" if chosen else "")
            item.setStyleSheet(f"background: {color}; color: {readable_on(color)};")
        for slider, value in ((self.scale, prefs.look.scale), (self.spacing, prefs.look.spacing)):
            if slider.value() != value:
                slider.setValue(value)


class CalculatorWindow(QWidget):
    def __init__(self, trigger: Trigger, preferences: Preferences | None = None) -> None:
        super().__init__()
        self.setObjectName("calculator")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setWindowTitle("Calculatrice")
        self.setMinimumSize(330, 500)
        self.resize(350, 570)
        self.trigger = trigger
        self.preferences = preferences or Preferences()
        self._compact = False
        self._normal_size = QSize(350, 570)
        self._panel_open = False
        self._applying = False
        # Minuterie enfant de la fenêtre : elle disparaît avec elle.
        self._later = QTimer(self, singleShot=True, interval=0)
        self._later.timeout.connect(self._place_panel)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addLayout(self._build_header())
        root.addWidget(self._build_banner())
        self.stack = QStackedWidget()
        self.center = QHBoxLayout()
        self.center.setSpacing(0)
        self.center.addWidget(self.stack, 1)
        root.addLayout(self.center, 1)

        self.pages: dict[str, tuple[str, QWidget]] = {
            "standard": ("Standard", StandardPage()),
            "scientific": ("Scientifique", ScientificPage()),
            "graphing": ("Graphique", GraphPage()),
            "programmer": ("Programmeur", ProgrammerPage()),
            "date": ("Calcul de la date", DatePage()),
        }
        for category in CATEGORIES:
            self.pages[category.key] = (category.title, ConverterPage(category))
        self.settings = SettingsPage(self)
        self.pages["settings"] = ("Paramètres", self.settings)
        for _title, page in self.pages.values():
            self.stack.addWidget(page)
        self.panel = SidePanel(self)
        for _title, page in self.pages.values():
            if isinstance(page, KeypadPage):
                page.changed.connect(self.panel.refresh_later)
                page.panel_requested.connect(self._open_memory)
        self.drawer = self._build_drawer()

        self._player = QTimer(self, interval=STEP_MS)
        self._player.timeout.connect(self._advance)
        self._unsubscribe = trigger.subscribe(self._on_status)
        QGuiApplication.styleHints().colorSchemeChanged.connect(self._scheme_changed)
        self.show_page("standard")
        self.apply_theme()
        self.setFocus()

    # --- construction -----------------------------------------------------------------------
    def _build_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setContentsMargins(4, 4, 4, 4)
        header.setSpacing(2)
        self.menu_button = button(
            icons.MENU, self.toggle_drawer, icon=True, tip="Ouvrir la navigation"
        )
        self.title = label(role="title")
        self.pin_button = button(
            icons.PIN, self.toggle_compact, icon=True, tip="Conserver au premier plan"
        )
        self.simulation_button = button(
            "Simulation",
            self.start_simulation,
            tip="Lancer la simulation pédagogique (données fictives)",
        )
        self.simulation_button.setObjectName("simulation")
        self.history_button = button(
            icons.HISTORY, self.toggle_panel, icon=True, tip="Historique et mémoire"
        )
        for item in (self.menu_button, self.pin_button, self.history_button):
            item.setFixedSize(38, 36)
        header.addWidget(self.menu_button)
        header.addWidget(self.title)
        header.addWidget(self.pin_button)
        header.addStretch(1)
        header.addWidget(self.simulation_button)
        header.addWidget(self.history_button)
        return header

    def _build_banner(self) -> QFrame:
        self.banner = QFrame()
        self.banner.setObjectName("banner")
        row = QHBoxLayout(self.banner)
        row.setContentsMargins(8, 4, 2, 4)
        self.banner_text = label(wrap=True)
        close = button(icons.CLOSE, self.banner.hide, icon=True, tip="Masquer ce message")
        close.setFixedSize(28, 28)
        row.addWidget(self.banner_text, 1)
        row.addWidget(close)
        self.banner.hide()
        return self.banner

    def _build_drawer(self) -> QFrame:
        drawer = QFrame(self)
        drawer.setObjectName("drawer")
        drawer.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        outer = QVBoxLayout(drawer)
        outer.setContentsMargins(4, 4, 4, 4)
        top = button(icons.MENU, self.toggle_drawer, icon=True, tip="Fermer la navigation")
        top.setFixedSize(38, 36)
        outer.addWidget(top)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setStyleSheet("background: transparent;")
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(1)
        self.nav: dict[str, QPushButton] = {}
        group = QButtonGroup(self)
        for key, (title, _page) in self.pages.items():
            if key == "standard":
                column.addWidget(label("Calculatrice", "section"))
            elif key == CATEGORIES[0].key:
                column.addWidget(label("Convertisseur", "section"))
            item = button(title, lambda k=key: self.show_page(k), role="nav", checkable=True)
            group.addButton(item)
            self.nav[key] = item
            (outer if key == "settings" else column).addWidget(item)
        area.setWidget(body)
        outer.insertWidget(1, area, 1)
        drawer.hide()
        return drawer

    # --- navigation -------------------------------------------------------------------------
    @property
    def keypad(self) -> KeypadPage | None:
        page = self.stack.currentWidget()
        return page if isinstance(page, KeypadPage) else None

    def show_page(self, key: str) -> None:
        if self._compact and key != "standard":
            self.toggle_compact()
        title, page = self.pages[key]
        self.stack.setCurrentWidget(page)
        self.title.setText(title)
        self.nav[key].setChecked(True)
        self.drawer.hide()
        self._panel_open = False
        self.pin_button.setVisible(key == "standard")
        if isinstance(page, KeypadPage):
            page.refresh()
        self._place_panel()
        self.setFocus()

    def toggle_drawer(self) -> None:
        self.drawer.setGeometry(0, 0, min(270, self.width()), self.height())
        self.drawer.setVisible(self.drawer.isHidden())
        self.drawer.raise_()

    def toggle_panel(self) -> None:
        self._panel_open = not self._panel_open
        self._place_panel()

    def _open_memory(self) -> None:
        self.panel.show_tab(1)
        self._panel_open = True
        self._place_panel()

    def _place_panel(self) -> None:
        """Volet ancré à droite si la place le permet, sinon superposé au pavé."""
        docked = self.width() >= DOCK_FROM and self.keypad is not None and not self._compact
        available = self.keypad is not None and not self._compact
        self.history_button.setVisible(available and not docked)
        self.center.setContentsMargins(0, 0, PANEL_WIDTH if docked else 0, 0)
        top = self.stack.mapTo(self, QPoint(0, 0)).y()
        if docked:
            self.panel.setGeometry(
                self.width() - PANEL_WIDTH, top, PANEL_WIDTH, self.height() - top
            )
        else:
            top = max(top, round(self.height() * 0.34))
            self.panel.setGeometry(0, top, self.width(), self.height() - top)
        self.panel.setVisible(docked or (available and self._panel_open))
        self.panel.raise_()

    def resizeEvent(self, _event) -> None:  # noqa: N802
        if not hasattr(self, "drawer"):
            return
        self.drawer.setGeometry(0, 0, min(270, self.width()), self.height())
        self._later.start()

    def mousePressEvent(self, _event) -> None:  # noqa: N802
        self.drawer.hide()

    def toggle_compact(self) -> None:
        """Vue réduite toujours visible, propre au mode Standard."""
        self._compact = not self._compact
        page = self.pages["standard"][1]
        page.set_compact(self._compact)
        visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self._compact)
        self.menu_button.setVisible(not self._compact)
        self.title.setVisible(not self._compact)
        self.pin_button.setText(icons.UNPIN if self._compact else icons.PIN)
        self.pin_button.setToolTip(
            "Revenir à l'affichage complet" if self._compact else "Conserver au premier plan"
        )
        if self._compact:
            self._normal_size = self.size()
            self.setMinimumSize(240, 320)
            self.resize(260, 360)
        else:
            self.setMinimumSize(330, 500)
            self.resize(self._normal_size)
        self._place_panel()
        if visible:
            self.show()

    # --- apparence --------------------------------------------------------------------------
    def set_skin(self, skin: Skin) -> None:
        self.preferences.skin = skin
        self.apply_theme()

    def customize(self, **changes: object) -> None:
        self.preferences.update(**changes)
        self.apply_theme()

    def reset_look(self) -> None:
        self.preferences.looks[self.preferences.skin] = Look()
        self.apply_theme()

    def _scheme_changed(self, _scheme: object) -> None:
        self.apply_theme()

    def apply_theme(self) -> None:
        if self._applying:
            return
        self._applying = True
        prefs = self.preferences
        dark = QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        self.palette_ = build_palette(prefs.skin, prefs.look, dark)
        self.setStyleSheet(stylesheet(prefs.skin, prefs.look, self.palette_))
        p = self.palette_
        for _title, page in self.pages.values():
            if hasattr(page, "set_spacing"):
                page.set_spacing(prefs.look.spacing)
            if isinstance(page, KeypadPage):
                page.expression.set_color(p.muted)
                page.result.set_color(p.text)
            elif isinstance(page, ConverterPage):
                for readout in page.readouts:
                    readout.set_color(p.text)
            elif isinstance(page, GraphPage):
                page.set_palette(p.dark, p.panel if p.dark else "#ffffff", p.text, p.muted)
        self.settings.sync()
        self._applying = False

    # --- simulation -------------------------------------------------------------------------
    def start_simulation(self) -> None:
        if self.trigger.status.running:
            return
        self.trigger.begin()
        self._player.start()

    def _advance(self) -> None:
        if not self.trigger.status.running or not self.trigger.advance():
            self._player.stop()

    def _on_status(self, status) -> None:  # noqa: ANN001
        self.simulation_button.setEnabled(not status.running)
        if status.running:
            text = (
                f"Simulation en cours : {status.unavailable} fichier(s) fictif(s) "
                f"indisponible(s) sur {status.total}."
            )
        elif status.unavailable:
            text = (
                f"Incident simulé : {status.unavailable} fichier(s) fictif(s) indisponible(s) "
                f"sur {status.total}. La restauration se fait depuis le SOC Dashboard."
            )
        else:
            text = "Tous les fichiers fictifs sont disponibles."
        self.banner_text.setText(text)
        self.banner.setVisible(
            status.running or bool(status.unavailable) or not self.banner.isHidden()
        )
        self._later.start()

    # --- clavier ----------------------------------------------------------------------------
    MODE_KEYS = {
        "Alt+1": "standard",
        "Alt+2": "scientific",
        "Alt+3": "graphing",
        "Alt+4": "programmer",
        "Alt+5": "date",
    }
    NAMED = {
        Qt.Key.Key_Return: "Enter",
        Qt.Key.Key_Enter: "Enter",
        Qt.Key.Key_Escape: "Escape",
        Qt.Key.Key_Delete: "Delete",
        Qt.Key.Key_Backspace: "Backspace",
    }

    def key_name(self, event: QKeyEvent) -> str:
        key, modifiers = event.key(), event.modifiers()
        control = bool(modifiers & Qt.KeyboardModifier.ControlModifier)
        alt = bool(modifiers & Qt.KeyboardModifier.AltModifier)
        if key in self.NAMED:
            return self.NAMED[key]
        if Qt.Key.Key_F1 <= key <= Qt.Key.Key_F12:
            return f"F{key - Qt.Key.Key_F1 + 1}"
        if control != alt and Qt.Key.Key_0 <= key <= Qt.Key.Key_Z:  # AltGr = Ctrl+Alt
            return ("Ctrl+" if control else "Alt+") + chr(key)
        return event.text().upper()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        name = self.key_name(event)
        page = self.stack.currentWidget()
        if not self.drawer.isHidden() and name == "Escape":
            self.drawer.hide()
        elif self._panel_open and name == "Escape":
            self.toggle_panel()
        elif name in self.MODE_KEYS:
            self.show_page(self.MODE_KEYS[name])
        elif name == "Ctrl+H" and self.keypad:
            self.panel.show_tab(0)
            self.toggle_panel()
        elif name == "Ctrl+C":
            self.copy()
        elif name == "Ctrl+V":
            self.paste()
        elif not (hasattr(page, "press_key") and name and page.press_key(name)):
            super().keyPressEvent(event)

    def copy(self) -> None:
        page = self.stack.currentWidget()
        text = page.calc.display if isinstance(page, KeypadPage) else getattr(page, "copy_text", "")
        if text:
            QGuiApplication.clipboard().setText(text.replace("\u202f", ""))

    def paste(self) -> None:
        text = QGuiApplication.clipboard().text()
        page = self.stack.currentWidget()
        if isinstance(page, KeypadPage):
            page.calc.paste(text)
            page.refresh()
        elif isinstance(page, ConverterPage):
            page.paste(text)

    def changeEvent(self, event) -> None:  # noqa: N802
        if event.type() == QEvent.Type.ActivationChange and not self.isActiveWindow():
            self.drawer.hide()
        super().changeEvent(event)
