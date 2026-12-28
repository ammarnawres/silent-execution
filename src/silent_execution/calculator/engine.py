"""Automates de calcul des modes Standard, Scientifique et Programmeur.

``Calculator`` gère la saisie, l'expression, les parenthèses, la répétition de « = », la mémoire
et l'historique. Les modes ne fournissent que leurs opérateurs, priorités et formats.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from enum import IntEnum, StrEnum
from typing import Any

from . import functions as fn
from .numbers import (
    CTX,
    INVALID,
    UNDEFINED,
    ZERO,
    CalcError,
    format_decimal,
    format_entry,
    group_digits,
    parse_number,
)

HISTORY_LIMIT = 20
MAX_OPEN_PARENS = 25


@dataclass(frozen=True, slots=True)
class Operator:
    symbol: str
    precedence: int
    apply: Callable[[Any, Any], Any]


@dataclass(frozen=True, slots=True)
class HistoryItem:
    expression: str
    result: str
    value: Any


class Calculator(ABC):
    operators: dict[str, Operator]
    allows_parens = True
    zero: Any = ZERO

    def __init__(self) -> None:
        self.memory: list[Any] = []
        self.history: list[HistoryItem] = []
        self.clear_all()

    # --- à fournir par les modes ------------------------------------------------------------
    @abstractmethod
    def format(self, value: Any) -> str: ...

    @abstractmethod
    def format_entry(self, entry: str) -> str: ...

    @abstractmethod
    def parse_entry(self, entry: str) -> Any: ...

    @abstractmethod
    def accepts(self, entry: str) -> bool:
        """La saisie obtenue après l'ajout d'un chiffre est-elle encore permise ?"""

    @abstractmethod
    def parse_paste(self, text: str) -> Any | None: ...

    # --- état -------------------------------------------------------------------------------
    def clear_all(self) -> None:
        self._reset_expression()
        self._entry: str | None = "0"
        self._value = self.zero
        self._repeat: tuple[str, Any, str] | None = None
        self.error: str | None = None

    def _reset_expression(self) -> None:
        self._values: list[Any] = []
        self._ops: list[str] = []
        self._trail: list[str] = []
        self._text: str | None = None
        self._grouped = False
        self._ready = True
        self._done = False
        self._final = ""

    @property
    def value(self) -> Any:
        return self.parse_entry(self._entry) if self._entry is not None else self._value

    @property
    def display(self) -> str:
        if self.error:
            return self.error
        if self._entry is not None:
            return self.format_entry(self._entry)
        return self.format(self._value)

    @property
    def expression(self) -> str:
        if self._done:
            return self._final
        return " ".join(self._trail + ([self._text] if self._text else []))

    @property
    def open_parens(self) -> int:
        return self._ops.count("(")

    @property
    def is_typing(self) -> bool:
        return self._entry is not None

    def _set_operand(self, value: Any, text: str | None = None) -> None:
        self._entry = None
        self._value = value
        self._text = text
        self._grouped = False
        self._ready = True

    def _attempt(self, action: Callable[[], None]) -> None:
        try:
            action()
        except CalcError as problem:
            trail = self.expression
            self._reset_expression()
            self._entry = None
            self._value = self.zero
            self._repeat = None
            self._final, self._done = trail, True
            self.error = str(problem)

    # --- saisie -----------------------------------------------------------------------------
    def _start_entry(self) -> str:
        """Prépare une saisie et renvoie son contenu actuel."""
        if self.error:
            self.clear_all()
        if self._done:
            self._reset_expression()
            self._entry = None
        if self._grouped:
            self.binary("mul")  # « (1+2)3 » : multiplication implicite
        if self._entry is None:
            self._entry = "0"
        self._text = None
        self._ready = True
        return self._entry

    def digit(self, char: str) -> None:
        entry = self._start_entry()
        if entry in ("0", "-0"):
            candidate = entry[:-1] + char
        else:
            candidate = entry + char
        if self.accepts(candidate):
            self._entry = candidate

    def backspace(self) -> None:
        if self.error:
            self.clear_all()
        elif self._done:
            self._final = ""
        elif self._entry is not None:
            shorter = self._entry[:-1]
            if shorter.endswith(("e+", "e-")):
                shorter = shorter[:-2] if self._entry[-1] == "0" else shorter + "0"
            self._entry = shorter if shorter not in ("", "-") else "0"

    def clear_entry(self) -> None:
        if self.error or self._done:
            self.clear_all()
        else:
            self._set_operand(self.zero)
            self._entry = "0"

    # --- calcul -----------------------------------------------------------------------------
    def _operand_text(self) -> str:
        return self._text or self.format(self.value)

    def _compute(self, op: str, left: Any, right: Any) -> Any:
        return self.operators[op].apply(left, right)

    def binary(self, op: str) -> None:
        if not self.error:
            self._attempt(lambda: self._binary(op))

    def _binary(self, op: str) -> None:
        if self._done:
            value = self._value
            self._reset_expression()
            self._set_operand(value)
        if not self._ready and self._ops and self._ops[-1] != "(":
            self._ops.pop()  # l'utilisateur change d'avis : le dernier opérateur est remplacé
            self._trail.pop()
            right = self._values.pop()
        else:
            right = self.value
            self._trail.append(self._operand_text())
        rank = self.operators[op].precedence
        while (
            self._ops and self._ops[-1] != "(" and self.operators[self._ops[-1]].precedence >= rank
        ):
            right = self._compute(self._ops.pop(), self._values.pop(), right)
        self._values.append(right)
        self._ops.append(op)
        self._trail.append(self.operators[op].symbol)
        self._set_operand(right)
        self._ready = False
        self._repeat = None

    def open_paren(self) -> None:
        if self.error or not self.allows_parens or self.open_parens >= MAX_OPEN_PARENS:
            return
        if self._done:
            self._reset_expression()
            self._entry = None
        elif self._ready and (self._text or self._entry not in (None, "0")):
            self.binary("mul")
        if self.error:
            return
        self._ops.append("(")
        self._trail.append("(")
        self._set_operand(self.zero)
        self._ready = False

    def close_paren(self) -> None:
        if not self.error and not self._done and self.open_parens:
            self._attempt(self._close_paren)

    def _close_paren(self) -> None:
        right = self.value
        self._trail.append(self._operand_text())
        while (op := self._ops.pop()) != "(":
            right = self._compute(op, self._values.pop(), right)
        start = len(self._trail) - 1 - self._trail[::-1].index("(")
        text = " ".join([*self._trail[start:], ")"])
        del self._trail[start:]
        self._set_operand(right, text)
        self._grouped = True

    def equals(self) -> None:
        if self.error:
            self.clear_all()
        else:
            self._attempt(self._equals)

    def _equals(self) -> None:
        right, text = self.value, self._operand_text()
        if self._done or not self._ops:
            if self._done:
                text = self.format(right)
            if self._repeat:
                op, operand, operand_text = self._repeat
                expression = f"{text} {self.operators[op].symbol} {operand_text} ="
                right = self._compute(op, right, operand)
            else:
                expression = f"{text} ="
        else:
            self._trail.append(text)
            repeat, fresh = None, True
            while self._ops:
                op = self._ops.pop()
                if op == "(":
                    self._trail.append(")")
                    repeat, fresh = None, True
                    continue
                if fresh:
                    repeat, fresh = (op, right, self.format(right)), False
                right = self._compute(op, self._values.pop(), right)
            self._repeat = repeat
            expression = " ".join([*self._trail, "="])
        self._finish(expression, right)
        self.history.insert(0, HistoryItem(expression, self.format(right), right))
        del self.history[HISTORY_LIMIT:]

    def _finish(self, expression: str, value: Any) -> None:
        self._reset_expression()
        self._set_operand(value)
        self._done, self._final = True, expression

    def _unary(self, label: str, function: Callable[[Any], Any]) -> None:
        """Applique une fonction et l'écrit autour de l'opérande : ``sqr(5)``."""
        if self.error:
            return

        def action() -> None:
            value = self.value
            inner = self._operand_text() if not self._done else self.format(value)
            grouped = self._grouped
            if self._done:
                self._reset_expression()
                self._repeat = None
            text = f"{label}{inner}" if grouped else f"{label}({inner})"
            self._text, self._grouped = text, False
            self._set_operand(function(value), text)

        self._attempt(action)

    def negate(self) -> None:
        if self.error:
            return
        if self._entry is not None:
            head, mark, exponent = self._entry.partition("e")
            if mark:
                flipped = ("-" if exponent[0] == "+" else "+") + exponent[1:]
                self._entry = f"{head}e{flipped}"
            elif self.value:
                self._entry = head[1:] if head.startswith("-") else "-" + head
        elif self.value:
            self._unary("negate", self._negated)

    def _negated(self, value: Any) -> Any:
        return -value

    def constant(self, value: Any) -> None:
        """Remplace l'opérande courant (π, e, mémoire, collage)."""
        if self.error:
            self.clear_all()
        if self._done:
            self._reset_expression()
        self._set_operand(value)

    def paste(self, text: str) -> bool:
        value = self.parse_paste(text)
        if value is None:
            return False
        self.constant(value)
        return True

    # --- mémoire et historique --------------------------------------------------------------
    def memory_store(self) -> None:
        if not self.error:
            self.memory.insert(0, self.value)
            self._seal_entry()

    def memory_recall(self, index: int = 0) -> None:
        if index < len(self.memory):
            self.constant(self.memory[index])

    def memory_add(self, index: int = 0, sign: int = 1) -> None:
        if self.error:
            return
        if not self.memory:
            self.memory.append(self.zero)
            index = 0
        op = self.operators["add" if sign > 0 else "sub"]
        try:
            self.memory[index] = op.apply(self.memory[index], self.value)
        except CalcError:
            return
        self._seal_entry()

    def memory_clear(self, index: int | None = None) -> None:
        if index is None:
            self.memory.clear()
        elif index < len(self.memory):
            del self.memory[index]

    def _seal_entry(self) -> None:
        """Après une touche mémoire, le chiffre suivant commence un nouveau nombre."""
        if self._entry is not None:
            self._value, self._entry = self.value, None

    def recall_history(self, index: int) -> None:
        if index < len(self.history):
            item = self.history[index]
            self.clear_all()
            self._finish(item.expression, item.value)


# --- modes décimaux ----------------------------------------------------------------------------
class DecimalCalculator(Calculator):
    digits = 16

    def __init__(self) -> None:
        self.scientific_notation = False
        super().__init__()

    def format(self, value: Decimal) -> str:
        return format_decimal(value, self.digits, self.scientific_notation)

    def format_entry(self, entry: str) -> str:
        return format_entry(entry)

    def parse_entry(self, entry: str) -> Decimal:
        return CTX.create_decimal(entry.replace(".e", "e").rstrip("."))

    def accepts(self, entry: str) -> bool:
        mantissa, mark, exponent = entry.partition("e")
        if mark:
            return len(exponent) <= 5
        significant = mantissa.lstrip("-").replace(".", "").lstrip("0")
        return len(significant) <= self.digits and len(mantissa) <= self.digits + 4

    def parse_paste(self, text: str) -> Decimal | None:
        return parse_number(text)

    def point(self) -> None:
        entry = self._start_entry()
        if "." not in entry and "e" not in entry:
            self._entry = entry + "."

    def unary(self, name: str) -> None:
        label, function = UNARY[name]
        self._unary(label, function)


UNARY: dict[str, tuple[str, Callable[[Decimal], Decimal]]] = {
    "square": ("sqr", fn.square),
    "cube": ("cube", fn.cube),
    "sqrt": ("√", fn.square_root),
    "cbrt": ("∛", fn.cube_root),
    "reciprocal": ("1/", fn.reciprocal),
    "abs": ("abs", fn.absolute),
    "factorial": ("fact", fn.factorial),
    "log": ("log", fn.log10),
    "ln": ("ln", fn.ln),
    "ten_power": ("10^", fn.ten_power),
    "two_power": ("2^", fn.two_power),
    "exp": ("e^", fn.exp),
    "floor": ("floor", fn.floor),
    "ceil": ("ceil", fn.ceiling),
    "dms": ("dms", fn.to_dms),
    "degrees": ("degrees", fn.to_degrees),
}


class StandardCalculator(DecimalCalculator):
    """Exécution immédiate, de gauche à droite et sans priorité : 2 + 3 × 4 = 20."""

    allows_parens = False
    operators = {
        "add": Operator("+", 1, fn.add),
        "sub": Operator("-", 1, fn.subtract),
        "mul": Operator("×", 1, fn.multiply),
        "div": Operator("÷", 1, fn.divide),
    }

    def percent(self) -> None:
        if not self.error:
            self._attempt(self._percent)

    def _percent(self) -> None:
        hundredth = fn.divide(self.value, Decimal(100))
        if self._done:
            self._reset_expression()
            self._set_operand(ZERO, "0")
        elif not self._ops:
            self._set_operand(ZERO, "0")
        else:
            if self._ops[-1] in ("add", "sub"):
                hundredth = fn.multiply(self._values[-1], hundredth)
            self._set_operand(hundredth, self.format(hundredth))


class ScientificCalculator(DecimalCalculator):
    digits = 32
    operators = {
        "add": Operator("+", 1, fn.add),
        "sub": Operator("-", 1, fn.subtract),
        "mul": Operator("×", 2, fn.multiply),
        "div": Operator("÷", 2, fn.divide),
        "mod": Operator("Mod", 2, fn.modulo),
        "pow": Operator("^", 3, fn.power),
        "root": Operator("yroot", 3, fn.root),
        "logb": Operator("log base", 3, fn.log_base),
    }

    def __init__(self) -> None:
        self.angle = fn.Angle.DEG
        super().__init__()

    def cycle_angle(self) -> None:
        units = list(fn.Angle)
        self.angle = units[(units.index(self.angle) + 1) % len(units)]

    def exponent(self) -> None:
        """Touche « exp » : passe la saisie en notation scientifique."""
        if self.error or self._done or self._entry is None or "e" in self._entry:
            return
        self._entry += "e+0" if "." in self._entry else ".e+0"

    def digit(self, char: str) -> None:
        if self._entry and self._entry.endswith(("e+0", "e-0")) and not self._done:
            self._entry = self._entry[:-1] + char
        else:
            super().digit(char)

    def trig(self, name: str) -> None:
        unit = self.angle
        if name.endswith("h"):
            self._unary(name, lambda x: fn.hyperbolic(name, x))
        else:
            suffix = {fn.Angle.DEG: "₀", fn.Angle.RAD: "ᵣ", fn.Angle.GRAD: "₉"}[unit]
            self._unary(name + suffix, lambda x: fn.trig(name, x, unit))


# --- mode programmeur --------------------------------------------------------------------------
class Base(IntEnum):
    HEX = 16
    DEC = 10
    OCT = 8
    BIN = 2


class Word(IntEnum):
    QWORD = 64
    DWORD = 32
    WORD = 16
    BYTE = 8


class ShiftMode(StrEnum):
    ARITHMETIC = "Décalage arithmétique"
    LOGICAL = "Décalage logique"
    ROTATE = "Décalage circulaire"
    ROTATE_CARRY = "Décalage circulaire avec retenue"


DIGITS = "0123456789ABCDEF"


class ProgrammerCalculator(Calculator):
    """Entiers signés en complément à deux, de 8 à 64 bits."""

    zero = 0

    def __init__(self) -> None:
        self.base = Base.DEC
        self.word = Word.QWORD
        self.shift_mode = ShiftMode.ARITHMETIC
        self._carry = 0
        w = self.wrap
        self.operators = {
            "or": Operator("OR", 1, lambda a, b: w(a | b)),
            "nor": Operator("NOR", 1, lambda a, b: w(~(a | b))),
            "xor": Operator("XOR", 1, lambda a, b: w(a ^ b)),
            "and": Operator("AND", 2, lambda a, b: w(a & b)),
            "nand": Operator("NAND", 2, lambda a, b: w(~(a & b))),
            "add": Operator("+", 3, lambda a, b: w(a + b)),
            "sub": Operator("-", 3, lambda a, b: w(a - b)),
            "mul": Operator("×", 4, lambda a, b: w(a * b)),
            "div": Operator("÷", 4, self._divide),
            "mod": Operator("%", 4, self._modulo),
            "lsh": Operator("Lsh", 4, lambda a, b: w(a << self._shift_count(b))),
            "rsh": Operator("Rsh", 4, lambda a, b: w(a >> self._shift_count(b))),
            "rshl": Operator("Rsh", 4, lambda a, b: w(self.unsigned(a) >> self._shift_count(b))),
        }
        super().__init__()

    # --- représentation ---------------------------------------------------------------------
    def wrap(self, value: int) -> int:
        value &= (1 << self.word) - 1
        return value - (1 << self.word) if value >> (self.word - 1) else value

    def unsigned(self, value: int) -> int:
        return value & ((1 << self.word) - 1)

    def in_base(self, value: int, base: Base) -> str:
        if base is Base.DEC:
            return ("-" if value < 0 else "") + group_digits(str(abs(value)))
        text = format(self.unsigned(value), {16: "X", 8: "o", 2: "b"}[base])
        if base is Base.BIN and value:
            text = text.zfill(-(-len(text) // 4) * 4)
        return group_digits(text, 3 if base is Base.OCT else 4, " ")

    def format(self, value: int) -> str:
        return self.in_base(value, self.base)

    def format_entry(self, entry: str) -> str:
        return self.format(self.parse_entry(entry))

    def parse_entry(self, entry: str) -> int:
        return self.wrap(int(entry, self.base))

    def accepts(self, entry: str) -> bool:
        if any(c not in DIGITS[: self.base] for c in entry.lstrip("-")):
            return False
        number = int(entry, self.base)
        if self.base is Base.DEC:
            return -(1 << (self.word - 1)) <= number < 1 << (self.word - 1)
        return number < 1 << self.word

    def digit(self, char: str) -> None:
        if char in DIGITS[: self.base]:
            super().digit(char)

    def parse_paste(self, text: str) -> int | None:
        cleaned = "".join(text.split()).upper()
        try:
            return self.wrap(int(cleaned, self.base))
        except ValueError:
            return None

    def _negated(self, value: int) -> int:
        return self.wrap(-value)

    def negate(self) -> None:
        if self.base is not Base.DEC:
            self._seal_entry()
        super().negate()

    # --- réglages ---------------------------------------------------------------------------
    def set_base(self, base: Base) -> None:
        self._seal_entry()
        self.base = base

    def set_word(self, word: Word) -> None:
        """Change la taille du mot en tronquant toutes les valeurs en cours."""
        self._seal_entry()
        self.word = word
        self._value = self.wrap(self._value)
        self._values = [self.wrap(v) for v in self._values]
        self.memory = [self.wrap(v) for v in self.memory]
        if self._repeat:
            op, operand, _ = self._repeat
            operand = self.wrap(operand)
            self._repeat = (op, operand, self.format(operand))

    def toggle_bit(self, index: int) -> None:
        if not self.error and 0 <= index < self.word:
            self.constant(self.wrap(self.unsigned(self.value) ^ (1 << index)))

    def bits(self) -> list[int]:
        """Bits du moins significatif au plus significatif."""
        raw = 0 if self.error else self.unsigned(self.value)
        return [raw >> i & 1 for i in range(self.word)]

    # --- opérations -------------------------------------------------------------------------
    def _divide(self, a: int, b: int) -> int:
        if not b:
            return int(fn.divide(Decimal(a), Decimal(0)))
        quotient = abs(a) // abs(b)
        return self.wrap(-quotient if (a < 0) != (b < 0) else quotient)

    def _modulo(self, a: int, b: int) -> int:
        if not b:
            raise CalcError(UNDEFINED)
        rest = abs(a) % abs(b)
        return -rest if a < 0 else rest

    def _shift_count(self, count: int) -> int:
        if count < 0:
            raise CalcError(INVALID)
        if count >= self.word:
            raise CalcError(UNDEFINED)
        return count

    def bit_not(self) -> None:
        self._unary("NOT", lambda v: self.wrap(~v))

    def shift(self, left: bool) -> None:
        """Touches de décalage : opérateur binaire, ou rotation d'un bit selon le mode choisi."""
        if self.shift_mode is ShiftMode.ARITHMETIC:
            self.binary("lsh" if left else "rsh")
        elif self.shift_mode is ShiftMode.LOGICAL:
            self.binary("lsh" if left else "rshl")
        elif self.shift_mode is ShiftMode.ROTATE:
            self._unary("RoL" if left else "RoR", lambda v: self._rotate(v, left, None))
        else:
            self._unary("RCL" if left else "RCR", lambda v: self._rotate(v, left, self._carry))

    def _rotate(self, value: int, left: bool, carry: int | None) -> int:
        raw = self.unsigned(value)
        out = raw >> (self.word - 1) if left else raw & 1
        incoming = out if carry is None else carry
        if carry is not None:
            self._carry = out
        rotated = (raw << 1) | incoming if left else (raw >> 1) | (incoming << (self.word - 1))
        return self.wrap(rotated)
