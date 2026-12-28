"""Pages Standard, Scientifique et Programmeur : écran, mémoire et pavé de touches."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QGridLayout,
    QHBoxLayout,
    QMenu,
    QPushButton,
    QRadioButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...calculator import functions as fn
from ...calculator.engine import (
    DIGITS,
    Base,
    Calculator,
    ProgrammerCalculator,
    ScientificCalculator,
    ShiftMode,
    StandardCalculator,
    Word,
)
from .. import icons
from .widgets import FittedText, Flyout, button, label, restyle

Key = tuple[str, str, Callable[[], object], str]  # texte, rôle, action, infobulle


class KeypadPage(QWidget):
    changed = Signal()
    panel_requested = Signal()

    def __init__(self, calc: Calculator) -> None:
        super().__init__()
        self.setObjectName("page")
        self.calc = calc
        self.expression = FittedText(14, 12, elide=True)
        self.result = FittedText(46, 16, bold=True)
        self.grid = QGridLayout()
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.keys: dict[str, QPushButton] = {}
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(4, 0, 4, 4)
        self.column.setSpacing(2)
        self.column.addWidget(self.expression)
        self.column.addWidget(self.result)

    # --- construction -----------------------------------------------------------------------
    def do(self, action: Callable[[], object]) -> Callable[[], None]:
        def run() -> None:
            action()
            self.refresh()

        return run

    def digit_key(self, char: str) -> Key:
        return (char, "number", lambda: self.calc.digit(char), "")

    def operator_key(self, text: str, op: str, tip: str) -> Key:
        return (text, "operator", lambda: self.calc.binary(op), tip)

    def place(self, rows: list[list[Key]], start: int = 0) -> None:
        for r, row in enumerate(rows, start):
            self.grid.setRowStretch(r, 1)
            for c, (text, role, action, tip) in enumerate(row):
                self.grid.setColumnStretch(c, 1)
                glyph = len(text) == 1 and "\ue000" <= text <= "\uf8ff"
                item = button(text, self.do(action), role=role, icon=glyph, tip=tip, expand=True)
                self.grid.addWidget(item, r, c)
                self.keys[tip or text] = item

    def memory_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(0)
        self.memory_buttons = []
        for text, action, tip, needs_memory in (
            ("MC", self.calc.memory_clear, "Effacer toute la mémoire", True),
            ("MR", self.calc.memory_recall, "Rappeler la mémoire", True),
            ("M+", self.calc.memory_add, "Ajouter à la mémoire", False),
            ("M−", lambda: self.calc.memory_add(sign=-1), "Soustraire de la mémoire", False),
            ("MS", self.calc.memory_store, "Stocker en mémoire", False),
            ("M▾", self.panel_requested.emit, "Ouvrir la mémoire", True),
        ):
            item = button(text, self.do(action), role="memory", tip=tip, expand=False)
            row.addWidget(item, 1)
            self.memory_buttons.append((item, needs_memory))
        return row

    def set_spacing(self, spacing: int) -> None:
        self.grid.setSpacing(spacing)

    def refresh(self) -> None:
        self.expression.set_text(self.calc.expression)
        self.result.set_text(self.calc.display)
        for item, needs_memory in getattr(self, "memory_buttons", ()):
            item.setEnabled(not self.calc.error and (bool(self.calc.memory) or not needs_memory))
        self.changed.emit()

    # --- clavier ----------------------------------------------------------------------------
    def shortcuts(self) -> dict[str, Callable[[], object]]:
        calc = self.calc
        return {
            "+": lambda: calc.binary("add"),
            "-": lambda: calc.binary("sub"),
            "*": lambda: calc.binary("mul"),
            "/": lambda: calc.binary("div"),
            "=": calc.equals,
            "(": calc.open_paren,
            ")": calc.close_paren,
            "Enter": calc.equals,
            "Escape": calc.clear_all,
            "Delete": calc.clear_entry,
            "Backspace": calc.backspace,
            "F9": calc.negate,
            "Ctrl+M": calc.memory_store,
            "Ctrl+P": calc.memory_add,
            "Ctrl+Q": lambda: calc.memory_add(sign=-1),
            "Ctrl+R": calc.memory_recall,
            "Ctrl+L": calc.memory_clear,
        }

    def press_key(self, name: str) -> bool:
        action = self.shortcuts().get(name)
        allowed = DIGITS if isinstance(self.calc, ProgrammerCalculator) else DIGITS[:10]
        if action is None and len(name) == 1 and name.upper() in allowed:
            action = partial(self.calc.digit, name.upper())
        if action is None:
            return False
        action()
        self.refresh()
        return True


class StandardPage(KeypadPage):
    calc: StandardCalculator

    def __init__(self) -> None:
        super().__init__(StandardCalculator())
        calc, d, op = self.calc, self.digit_key, self.operator_key
        self.memory_bar = QWidget()
        self.memory_bar.setLayout(self.memory_row())
        self.memory_bar.layout().setContentsMargins(0, 0, 0, 0)
        self.column.addWidget(self.memory_bar)
        self.column.addLayout(self.grid, 1)
        o = "operator"
        self.place(
            [
                [
                    (icons.PERCENT, o, calc.percent, "Pourcentage"),
                    ("CE", o, calc.clear_entry, "Effacer l'entrée"),
                    ("C", o, calc.clear_all, "Effacer"),
                    (icons.BACKSPACE, o, calc.backspace, "Retour arrière"),
                ],
                [
                    ("¹⁄ₓ", o, lambda: calc.unary("reciprocal"), "Inverse"),
                    ("x²", o, lambda: calc.unary("square"), "Carré"),
                    (icons.ROOT, o, lambda: calc.unary("sqrt"), "Racine carrée"),
                    op(icons.DIVIDE, "div", "Diviser par"),
                ],
                [d("7"), d("8"), d("9"), op(icons.MULTIPLY, "mul", "Multiplier par")],
                [d("4"), d("5"), d("6"), op(icons.SUBTRACT, "sub", "Moins")],
                [d("1"), d("2"), d("3"), op(icons.ADD, "add", "Plus")],
                [
                    ("⁺⁄₋", "number", calc.negate, "Positif ou négatif"),
                    d("0"),
                    (",", "number", calc.point, "Séparateur décimal"),
                    (icons.EQUALS, "equals", calc.equals, "Est égal à"),
                ],
            ]
        )

    def set_compact(self, compact: bool) -> None:
        """Vue réduite « Conserver au premier plan » : moins de touches, comme sous Windows."""
        self.memory_bar.setVisible(not compact)
        for column in range(4):
            for row in (0, 1):
                item = self.grid.itemAtPosition(row, column).widget()
                item.setVisible(
                    not compact
                    or item
                    in (self.keys["Effacer"], self.keys["Retour arrière"], self.keys["Diviser par"])
                )
        self.grid.setRowStretch(0, 1)

    def shortcuts(self) -> dict[str, Callable[[], object]]:
        calc = self.calc
        return super().shortcuts() | {
            ",": calc.point,
            ".": calc.point,
            "%": calc.percent,
            "Q": lambda: calc.unary("square"),
            "R": lambda: calc.unary("reciprocal"),
            "@": lambda: calc.unary("sqrt"),
        }


class ScientificPage(KeypadPage):
    calc: ScientificCalculator

    def __init__(self) -> None:
        super().__init__(ScientificCalculator())
        calc, d, op = self.calc, self.digit_key, self.operator_key
        top = QHBoxLayout()
        self.angle = button(
            "DEG",
            self.do(calc.cycle_angle),
            role="memory",
            tip="Unité d'angle : degrés, radians ou grades",
        )
        self.notation = button(
            "F-E",
            self.do(self._toggle_notation),
            role="memory",
            checkable=True,
            tip="Notation scientifique",
        )
        top.addWidget(self.angle)
        top.addWidget(self.notation)
        top.addStretch(1)
        self.column.addLayout(top)
        self.column.addLayout(self.memory_row())

        menus = QHBoxLayout()
        self.trig_flyout = self._trig_flyout()
        self.function_flyout = self._function_flyout()
        self.trig_button = button(
            "Trigonométrie ▾", lambda: self.trig_flyout.show_under(self.trig_button)
        )
        self.function_button = button(
            "Fonction ▾", lambda: self.function_flyout.show_under(self.function_button)
        )
        menus.addWidget(self.trig_button)
        menus.addWidget(self.function_button)
        menus.addStretch(1)
        self.column.addLayout(menus)
        self.column.addLayout(self.grid, 1)

        self.second = False
        o = "operator"
        self.place(
            [
                [
                    ("2ⁿᵈ", o, self._toggle_second, "Fonctions secondaires"),
                    ("π", o, lambda: calc.constant(fn.PI), "Pi"),
                    ("e", o, lambda: calc.constant(fn.E), "Nombre d'Euler"),
                    ("C", o, calc.clear_all, "Effacer"),
                    (icons.BACKSPACE, o, calc.backspace, "Retour arrière"),
                ],
                [
                    self._dual("square", "cube"),
                    ("¹⁄ₓ", o, lambda: calc.unary("reciprocal"), "Inverse"),
                    ("|x|", o, lambda: calc.unary("abs"), "Valeur absolue"),
                    ("exp", o, calc.exponent, "Exposant"),
                    op("mod", "mod", "Modulo"),
                ],
                [
                    self._dual("sqrt", "cbrt"),
                    ("(", o, calc.open_paren, "Parenthèse ouvrante"),
                    (")", o, calc.close_paren, "Parenthèse fermante"),
                    ("n!", o, lambda: calc.unary("factorial"), "Factorielle"),
                    op(icons.DIVIDE, "div", "Diviser par"),
                ],
                [
                    self._dual("pow", "root"),
                    d("7"),
                    d("8"),
                    d("9"),
                    op(icons.MULTIPLY, "mul", "Multiplier par"),
                ],
                [
                    self._dual("ten_power", "two_power"),
                    d("4"),
                    d("5"),
                    d("6"),
                    op(icons.SUBTRACT, "sub", "Moins"),
                ],
                [self._dual("log", "logb"), d("1"), d("2"), d("3"), op(icons.ADD, "add", "Plus")],
                [
                    self._dual("ln", "exp"),
                    ("⁺⁄₋", "number", calc.negate, "Positif ou négatif"),
                    d("0"),
                    (",", "number", calc.point, "Séparateur décimal"),
                    (icons.EQUALS, "equals", calc.equals, "Est égal à"),
                ],
            ]
        )
        self._label_duals()

    DUAL_LABELS = {
        "square": ("x²", "Carré"),
        "cube": ("x³", "Cube"),
        "sqrt": ("²√x", "Racine carrée"),
        "cbrt": ("³√x", "Racine cubique"),
        "pow": ("xʸ", "Puissance"),
        "root": ("ʸ√x", "Racine y-ième"),
        "ten_power": ("10ˣ", "Puissance de dix"),
        "two_power": ("2ˣ", "Puissance de deux"),
        "log": ("log", "Logarithme décimal"),
        "logb": ("logᵧx", "Logarithme de base y"),
        "ln": ("ln", "Logarithme népérien"),
        "exp": ("eˣ", "Exponentielle"),
    }

    def _dual(self, first: str, second: str) -> Key:
        def run() -> None:
            name = second if self.second else first
            (self.calc.binary if name in self.calc.operators else self.calc.unary)(name)

        return (first, "operator", run, f"dual:{first}:{second}")

    def _label_duals(self) -> None:
        for key, item in self.keys.items():
            if key.startswith("dual:"):
                _, first, second = key.split(":")
                text, tip = self.DUAL_LABELS[second if self.second else first]
                item.setText(text)
                item.setToolTip(tip)
                item.setAccessibleName(tip)
        restyle(self.keys["Fonctions secondaires"], active="true" if self.second else "false")

    def _toggle_second(self) -> None:
        self.second = not self.second
        self._label_duals()

    def _toggle_notation(self) -> None:
        self.calc.scientific_notation = not self.calc.scientific_notation

    def _trig_flyout(self) -> Flyout:
        flyout = Flyout(self)
        grid = QGridLayout(flyout)
        grid.setSpacing(2)
        state = {"second": False, "hyp": False}
        keys: dict[str, QPushButton] = {}

        def name_of(base: str) -> str:
            return ("a" if state["second"] else "") + base + ("h" if state["hyp"] else "")

        def relabel() -> None:
            for base, item in keys.items():
                item.setText(
                    base + ("h" if state["hyp"] else "") + ("⁻¹" if state["second"] else "")
                )
            restyle(second, active=str(state["second"]).lower())
            restyle(hyp, active=str(state["hyp"]).lower())

        def toggle(name: str) -> None:
            state[name] = not state[name]
            relabel()

        def apply(base: str) -> None:
            self.do(lambda: self.calc.trig(name_of(base)))()
            flyout.hide()

        second = button(
            "2ⁿᵈ", lambda: toggle("second"), role="operator", tip="Fonctions réciproques"
        )
        hyp = button("hyp", lambda: toggle("hyp"), role="operator", tip="Fonctions hyperboliques")
        grid.addWidget(second, 0, 0)
        grid.addWidget(hyp, 1, 0)
        for i, base in enumerate(("sin", "cos", "tan", "sec", "csc", "cot")):
            keys[base] = button(base, lambda b=base: apply(b), role="operator")
            keys[base].setMinimumSize(68, 38)
            grid.addWidget(keys[base], i // 3, i % 3 + 1)
        self.trig_keys, self.trig_toggle = keys, toggle
        relabel()
        return flyout

    def _function_flyout(self) -> Flyout:
        flyout = Flyout(self)
        grid = QGridLayout(flyout)
        grid.setSpacing(2)
        entries = (
            ("|x|", lambda: self.calc.unary("abs"), "Valeur absolue"),
            ("⌊x⌋", lambda: self.calc.unary("floor"), "Partie entière inférieure"),
            ("⌈x⌉", lambda: self.calc.unary("ceil"), "Partie entière supérieure"),
            ("rand", lambda: self.calc.constant(fn.random_number()), "Nombre aléatoire"),
            ("→dms", lambda: self.calc.unary("dms"), "Degrés, minutes, secondes"),
            ("→deg", lambda: self.calc.unary("degrees"), "Degrés décimaux"),
        )
        for i, (text, action, tip) in enumerate(entries):

            def run(a: Callable = action) -> None:
                self.do(a)()
                flyout.hide()

            item = button(text, run, role="operator", tip=tip)
            item.setMinimumSize(74, 38)
            grid.addWidget(item, i // 3, i % 3)
        return flyout

    def refresh(self) -> None:
        self.angle.setText(self.calc.angle.value)
        self.notation.setChecked(self.calc.scientific_notation)
        restyle(self.notation, active=str(self.calc.scientific_notation).lower())
        count = self.calc.open_parens
        self.keys["Parenthèse ouvrante"].setText(f"( {count}" if count else "(")
        super().refresh()

    def shortcuts(self) -> dict[str, Callable[[], object]]:
        calc = self.calc

        def unary(name: str) -> Callable[[], None]:
            return lambda: calc.unary(name)

        def trig(name: str) -> Callable[[], None]:
            return lambda: calc.trig(name)

        return super().shortcuts() | {
            ",": calc.point,
            ".": calc.point,
            "%": lambda: calc.binary("mod"),
            "^": lambda: calc.binary("pow"),
            "Y": lambda: calc.binary("pow"),
            "Q": unary("square"),
            "#": unary("cube"),
            "@": unary("sqrt"),
            "R": unary("reciprocal"),
            "!": unary("factorial"),
            "L": unary("log"),
            "N": unary("ln"),
            "|": unary("abs"),
            "S": trig("sin"),
            "O": trig("cos"),
            "T": trig("tan"),
            "X": calc.exponent,
            "P": lambda: calc.constant(fn.PI),
            "E": lambda: calc.constant(fn.E),
            "V": self._toggle_notation,
            "F3": lambda: setattr(calc, "angle", fn.Angle.DEG),
            "F4": lambda: setattr(calc, "angle", fn.Angle.RAD),
            "F5": lambda: setattr(calc, "angle", fn.Angle.GRAD),
        }


class ProgrammerPage(KeypadPage):
    calc: ProgrammerCalculator

    def __init__(self) -> None:
        super().__init__(ProgrammerCalculator())
        calc, d, op = self.calc, self.digit_key, self.operator_key
        self.bases: dict[Base, QPushButton] = {}
        group = QButtonGroup(self)
        for base in Base:
            item = button(
                "",
                self.do(lambda b=base: calc.set_base(b)),
                role="base",
                checkable=True,
                tip=f"Base {base.value}",
            )
            group.addButton(item)
            self.bases[base] = item
            self.column.addWidget(item)

        tools = QHBoxLayout()
        self.pad_button = button(
            icons.CALCULATOR,
            lambda: self._show_bits(False),
            role="tab",
            icon=True,
            checkable=True,
            tip="Pavé numérique complet",
        )
        self.bit_button = button(
            "0101",
            lambda: self._show_bits(True),
            role="tab",
            checkable=True,
            tip="Pavé de basculement des bits",
        )
        self.word_button = button(
            "QWORD", self.do(self._cycle_word), role="memory", tip="Taille du mot"
        )
        tools.addWidget(self.pad_button)
        tools.addWidget(self.bit_button)
        tools.addWidget(self.word_button, 1)
        self.memory_buttons = []
        for text, action, tip, needs in (
            ("MS", calc.memory_store, "Stocker en mémoire", False),
            ("M▾", self.panel_requested.emit, "Ouvrir la mémoire", True),
        ):
            item = button(text, self.do(action), role="memory", tip=tip)
            tools.addWidget(item)
            self.memory_buttons.append((item, needs))
        self.column.addLayout(tools)

        menus = QHBoxLayout()
        self.bitwise_button = button("Au niveau du bit ▾", self._open_bitwise)
        self.shift_flyout = self._shift_flyout()
        self.shift_button = button(
            "Décalage de bits ▾", lambda: self.shift_flyout.show_under(self.shift_button)
        )
        menus.addWidget(self.bitwise_button)
        menus.addWidget(self.shift_button)
        menus.addStretch(1)
        self.column.addLayout(menus)

        o = "operator"
        self.place(
            [
                [
                    d("A"),
                    ("<<", o, lambda: calc.shift(True), "Décaler à gauche"),
                    (">>", o, lambda: calc.shift(False), "Décaler à droite"),
                    ("C", o, calc.clear_all, "Effacer"),
                    (icons.BACKSPACE, o, calc.backspace, "Retour arrière"),
                ],
                [
                    d("B"),
                    ("(", o, calc.open_paren, "Parenthèse ouvrante"),
                    (")", o, calc.close_paren, "Parenthèse fermante"),
                    op(icons.PERCENT, "mod", "Modulo"),
                    op(icons.DIVIDE, "div", "Diviser par"),
                ],
                [d("C"), d("7"), d("8"), d("9"), op(icons.MULTIPLY, "mul", "Multiplier par")],
                [d("D"), d("4"), d("5"), d("6"), op(icons.SUBTRACT, "sub", "Moins")],
                [d("E"), d("1"), d("2"), d("3"), op(icons.ADD, "add", "Plus")],
                [
                    d("F"),
                    ("⁺⁄₋", "number", calc.negate, "Positif ou négatif"),
                    d("0"),
                    (",", "number", lambda: None, "Séparateur décimal"),
                    (icons.EQUALS, "equals", calc.equals, "Est égal à"),
                ],
            ]
        )
        self.keys["Séparateur décimal"].setEnabled(False)
        pad = QWidget()
        pad.setLayout(self.grid)
        self.stack = QStackedWidget()
        self.stack.addWidget(pad)
        self.stack.addWidget(self._bit_pad())
        self.column.addWidget(self.stack, 1)
        self._show_bits(False)

    def _bit_pad(self) -> QWidget:
        pad = QWidget()
        grid = QGridLayout(pad)
        grid.setSpacing(0)
        grid.setContentsMargins(4, 4, 4, 4)
        self.bit_keys = []
        for index in range(64):
            item = button(
                "0",
                self.do(lambda i=index: self.calc.toggle_bit(i)),
                role="bit",
                checkable=True,
                tip=f"Bit {index}",
                expand=True,
            )
            row, place = 3 - index // 16, 15 - index % 16
            grid.addWidget(item, row * 2, place + place // 4)
            self.bit_keys.append(item)
            if index % 4 == 0:
                grid.addWidget(
                    label(str(index), "muted"),
                    row * 2 + 1,
                    place + place // 4,
                    alignment=Qt.AlignmentFlag.AlignCenter,
                )
        for gap in (4, 9, 14):
            grid.setColumnMinimumWidth(gap, 6)
        return pad

    def _show_bits(self, bits: bool) -> None:
        self.stack.setCurrentIndex(int(bits))
        self.pad_button.setChecked(not bits)
        self.bit_button.setChecked(bits)

    def _cycle_word(self) -> None:
        words = list(Word)
        self.calc.set_word(words[(words.index(self.calc.word) + 1) % 4])

    def bitwise_menu(self) -> QMenu:
        menu = QMenu(self)
        for name in ("AND", "OR", "NOT", "NAND", "NOR", "XOR"):
            run = (
                self.calc.bit_not if name == "NOT" else (lambda n=name: self.calc.binary(n.lower()))
            )
            menu.addAction(name, self.do(run))
        return menu

    def _open_bitwise(self) -> None:
        self.bitwise_menu().popup(
            self.bitwise_button.mapToGlobal(self.bitwise_button.rect().bottomLeft())
        )

    def _shift_flyout(self) -> Flyout:
        flyout = Flyout(self)
        column = QVBoxLayout(flyout)
        self.shift_choices = {}
        for mode in ShiftMode:
            item = QRadioButton(mode.value)
            item.setChecked(mode is self.calc.shift_mode)
            item.clicked.connect(self.do(lambda m=mode: self._set_shift(m)))
            item.clicked.connect(flyout.hide)
            column.addWidget(item)
            self.shift_choices[mode] = item
        return flyout

    def _set_shift(self, mode: ShiftMode) -> None:
        self.calc.shift_mode = mode

    def refresh(self) -> None:
        calc = self.calc
        for base, item in self.bases.items():
            text = "" if calc.error else calc.in_base(calc.value, base)
            if len(text) > 45:  # une valeur binaire longue tient sur deux lignes
                cut = text.index(" ", len(text) // 2 - 1)
                text = text[:cut] + "\n          " + text[cut + 1 :]
            item.setText(f"{base.name}    {text}")
            item.setChecked(base is calc.base)
        for char in "0123456789ABCDEF":
            enabled = int(char, 16) < calc.base
            self.keys[char].setEnabled(enabled)
        self.word_button.setText(calc.word.name)
        for i, item in enumerate(self.bit_keys):
            item.setEnabled(i < calc.word)
        for i, bit in enumerate(calc.bits()):
            self.bit_keys[i].setText(str(bit))
            self.bit_keys[i].setChecked(bool(bit))
        for item in self.bit_keys[calc.word :]:
            item.setText("0")
            item.setChecked(False)
        count = calc.open_parens
        self.keys["Parenthèse ouvrante"].setText(f"( {count}" if count else "(")
        super().refresh()

    def shortcuts(self) -> dict[str, Callable[[], object]]:
        calc = self.calc

        def base(value: Base) -> Callable[[], None]:
            return lambda: calc.set_base(value)

        def word(value: Word) -> Callable[[], None]:
            return lambda: calc.set_word(value)

        return super().shortcuts() | {
            "%": lambda: calc.binary("mod"),
            "&": lambda: calc.binary("and"),
            "|": lambda: calc.binary("or"),
            "^": lambda: calc.binary("xor"),
            "~": calc.bit_not,
            "<": lambda: calc.shift(True),
            ">": lambda: calc.shift(False),
            "F5": base(Base.HEX),
            "F6": base(Base.DEC),
            "F7": base(Base.OCT),
            "F8": base(Base.BIN),
            "F12": word(Word.QWORD),
            "F2": word(Word.DWORD),
            "F3": word(Word.WORD),
            "F4": word(Word.BYTE),
        }
