"""Mode graphique : analyse d'équations, échantillonnage et étude numérique de fonctions.

L'analyseur est une descente récursive qui compile vers des fermetures Python. ``eval`` n'est
jamais utilisé : une saisie ne peut donc exécuter aucun code.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from dataclasses import dataclass

Env = dict[str, float]
Node = Callable[[Env], float]
NAN = float("nan")


class GraphError(ValueError):
    """Équation impossible à interpréter."""


def _cot(v: float) -> float:
    return 1 / math.tan(v)


FUNCTIONS: dict[str, Callable[[float], float]] = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "cot": _cot,
    "sec": lambda v: 1 / math.cos(v),
    "csc": lambda v: 1 / math.sin(v),
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "sinh": math.sinh,
    "cosh": math.cosh,
    "tanh": math.tanh,
    "sqrt": math.sqrt,
    "cbrt": math.cbrt,
    "ln": math.log,
    "log": math.log10,
    "exp": math.exp,
    "abs": abs,
    "floor": math.floor,
    "ceil": math.ceil,
    "sign": lambda v: float((v > 0) - (v < 0)),
}
TOKEN = re.compile(r"\s*(?:(\d+(?:[.,]\d+)?|[.,]\d+)|([a-zA-Zπ]+)|(<=|>=|≤|≥|[-+*/^()|=<>√²³]))")
NAMES = sorted([*FUNCTIONS, "pi"], key=len, reverse=True)
MAX_LENGTH = 200


def _split_word(word: str) -> list[str]:
    """``asinx`` devient ``asin x`` et ``ax`` devient ``a x``."""
    parts = []
    while word:
        known = next((n for n in NAMES if word.lower().startswith(n)), None)
        size = len(known) if known else 1
        parts.append(word[:size].lower())
        word = word[size:]
    return parts


def tokenize(text: str) -> list[tuple[str, str]]:
    source = text.replace("×", "*").replace("·", "*").replace("÷", "/").replace("−", "-")
    if len(source) > MAX_LENGTH:
        raise GraphError("Équation trop longue")
    tokens, position = [], 0
    source = source.rstrip()
    while position < len(source):
        match = TOKEN.match(source, position)
        if not match:
            raise GraphError(f"Caractère inattendu : {source[position:].strip()[:1]}")
        number, word, symbol = match.groups()
        if number:
            tokens.append(("num", number.replace(",", ".")))
        elif word:
            tokens += [("name", part) for part in _split_word(word)]
        else:
            tokens.append(("sym", {"≤": "<=", "≥": ">="}.get(symbol, symbol)))
        position = match.end()
    return tokens


def _power(a: float, b: float) -> float:
    result = a**b
    return NAN if isinstance(result, complex) else result


class _Parser:
    def __init__(self, tokens: list[tuple[str, str]]) -> None:
        self.tokens = tokens
        self.index = 0
        self.names: set[str] = set()
        self.in_bars = 0

    def peek(self) -> tuple[str, str]:
        return self.tokens[self.index] if self.index < len(self.tokens) else ("end", "")

    def take(self, symbol: str) -> bool:
        if self.peek() == ("sym", symbol):
            self.index += 1
            return True
        return False

    def expect(self, symbol: str) -> None:
        if not self.take(symbol):
            raise GraphError(f"« {symbol} » attendu")

    def sum(self) -> Node:
        left = self.product()
        while True:
            if self.take("+"):
                left = self._join(left, self.product(), lambda a, b: a + b)
            elif self.take("-"):
                left = self._join(left, self.product(), lambda a, b: a - b)
            else:
                return left

    def product(self) -> Node:
        left = self.signed()
        while True:
            if self.take("*"):
                left = self._join(left, self.signed(), lambda a, b: a * b)
            elif self.take("/"):
                left = self._join(left, self.signed(), lambda a, b: a / b)
            elif self._starts_factor():
                left = self._join(left, self.power(), lambda a, b: a * b)
            else:
                return left

    def _starts_factor(self) -> bool:
        kind, text = self.peek()
        return kind in ("num", "name") or text in ("(", "√") or (text == "|" and not self.in_bars)

    @staticmethod
    def _join(a: Node, b: Node, op: Callable[[float, float], float]) -> Node:
        return lambda env: op(a(env), b(env))

    def signed(self) -> Node:
        if self.take("-"):
            inner = self.signed()
            return lambda env: -inner(env)
        self.take("+")
        return self.power()

    def power(self) -> Node:
        base = self.atom()
        while self.peek()[1] in ("²", "³"):
            exponent = 2.0 if self.peek()[1] == "²" else 3.0
            self.index += 1
            base = self._join(base, lambda _env, n=exponent: n, _power)
        if self.take("^"):
            return self._join(base, self.signed(), _power)
        return base

    def atom(self) -> Node:
        kind, text = self.peek()
        self.index += 1
        if kind == "num":
            value = float(text)
            return lambda _env: value
        if text == "(":
            bars, self.in_bars = self.in_bars, 0
            inner = self.sum()
            self.expect(")")
            self.in_bars = bars
            return inner
        if text == "|":
            self.in_bars += 1
            inner = self.sum()
            self.expect("|")
            self.in_bars -= 1
            return lambda env: abs(inner(env))
        if text == "√":
            inner = self.atom()
            return lambda env: math.sqrt(inner(env))
        if kind == "name":
            if text in FUNCTIONS:
                function, inner = FUNCTIONS[text], self.power()
                return lambda env: function(inner(env))
            if text in ("pi", "π"):
                return lambda _env: math.pi
            if text == "e":
                return lambda _env: math.e
            self.names.add(text)
            return lambda env: env[text]
        raise GraphError("Expression incomplète" if kind == "end" else f"« {text} » inattendu")


RELATIONS = ("=", "<", ">", "<=", ">=")


@dataclass(frozen=True, slots=True)
class Equation:
    """``explicit`` : la courbe est y = f(x). Sinon ``value`` est la différence des membres."""

    text: str
    relation: str
    explicit: bool
    parameters: tuple[str, ...]
    _node: Node

    def value(self, x: float, y: float = 0.0, params: Env | None = None) -> float:
        env = {**dict.fromkeys(self.parameters, 1.0), **(params or {}), "x": x, "y": y}
        try:
            result = float(self._node(env))
        except (ValueError, ZeroDivisionError, OverflowError):
            return NAN
        return result if math.isfinite(result) else NAN

    def holds(self, difference: float) -> bool:
        return difference < 0 if "<" in self.relation else difference > 0


def parse_equation(text: str) -> Equation:
    tokens = tokenize(text)
    if not tokens:
        raise GraphError("Équation vide")
    cuts = [i for i, (kind, value) in enumerate(tokens) if kind == "sym" and value in RELATIONS]
    if len(cuts) > 1:
        raise GraphError("Une seule relation est permise")
    try:
        if not cuts:
            return _build(text, "=", None, tokens)
        cut = cuts[0]
        return _build(text, tokens[cut][1], tokens[:cut], tokens[cut + 1 :])
    except RecursionError:
        raise GraphError("Équation trop imbriquée") from None


def _parse_side(tokens: list[tuple[str, str]]) -> tuple[Node, set[str]]:
    parser = _Parser(tokens)
    node = parser.sum()
    if parser.index < len(tokens):
        raise GraphError(f"« {parser.peek()[1]} » inattendu")
    return node, parser.names


def _build(text: str, relation: str, left: list | None, right: list) -> Equation:
    node, names = _parse_side(right)
    explicit = relation == "=" and "y" not in names and left in (None, [("name", "y")])
    if left is None and "y" in names:
        raise GraphError("Ajoutez « = » pour une équation en x et y")
    if left is not None and not explicit:
        first, more = _parse_side(left)
        names |= more
        node = _Parser._join(first, node, lambda a, b: a - b)
    return Equation(text, relation, explicit, tuple(sorted(names - {"x", "y"})), node)


# --- tracé -------------------------------------------------------------------------------------
Point = tuple[float, float]


def sample(
    equation: Equation,
    x0: float,
    x1: float,
    y_span: float,
    count: int = 800,
    params: Env | None = None,
) -> list[list[Point]]:
    """Échantillonne y = f(x) en segments, coupés aux discontinuités."""
    segments: list[list[Point]] = [[]]
    step = (x1 - x0) / count
    previous = NAN
    for i in range(count + 1):
        x = x0 + i * step
        y = equation.value(x, 0.0, params)
        if math.isnan(y):
            segments.append([])
        else:
            jump = abs(y - previous) > y_span if not math.isnan(previous) else False
            if jump and _is_break(equation, x - step, x, previous, y, params):
                segments.append([])
            segments[-1].append((x, y))
        previous = y
    return [s for s in segments if len(s) > 1]


def _is_break(
    equation: Equation, a: float, b: float, ya: float, yb: float, params: Env | None
) -> bool:
    """Resserre l'intervalle : un saut qui ne diminue pas est une discontinuité."""
    first = abs(yb - ya)
    for _ in range(20):
        middle = (a + b) / 2
        ym = equation.value(middle, 0.0, params)
        if math.isnan(ym):
            return True
        if abs(ym - ya) > abs(yb - ym):
            b, yb = middle, ym
        else:
            a, ya = middle, ym
    return abs(yb - ya) > first / 2


def implicit_grid(
    equation: Equation,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    columns: int,
    rows: int,
    params: Env | None = None,
) -> list[list[float]]:
    dx, dy = (x1 - x0) / columns, (y1 - y0) / rows
    return [
        [equation.value(x0 + i * dx, y0 + j * dy, params) for i in range(columns + 1)]
        for j in range(rows + 1)
    ]


def contour(
    grid: list[list[float]], x0: float, x1: float, y0: float, y1: float
) -> list[tuple[Point, Point]]:
    """Ligne de niveau 0 par la méthode des « marching squares »."""
    rows, columns = len(grid) - 1, len(grid[0]) - 1
    dx, dy = (x1 - x0) / columns, (y1 - y0) / rows
    lines = []
    for j in range(rows):
        for i in range(columns):
            corners = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
            values = [grid[b][a] for a, b in corners]
            if any(math.isnan(v) for v in values):
                continue
            hits = []
            for k in range(4):
                va, vb = values[k], values[(k + 1) % 4]
                if (va < 0) != (vb < 0):
                    t = va / (va - vb)
                    (ax, ay), (bx, by) = corners[k], corners[(k + 1) % 4]
                    hits.append((x0 + (ax + t * (bx - ax)) * dx, y0 + (ay + t * (by - ay)) * dy))
            lines += [(hits[n], hits[n + 1]) for n in range(0, len(hits) - 1, 2)]
    return lines


# --- étude de fonction -------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Analysis:
    zeros: tuple[float, ...]
    intercept: float | None
    minima: tuple[Point, ...]
    maxima: tuple[Point, ...]
    parity: str


def _bisect(f: Callable[[float], float], a: float, b: float) -> float:
    fa = f(a)
    for _ in range(80):
        middle = (a + b) / 2
        fm = f(middle)
        if (fm < 0) == (fa < 0):
            a, fa = middle, fm
        else:
            b = middle
    return (a + b) / 2


def _golden(f: Callable[[float], float], a: float, b: float) -> float:
    ratio = (math.sqrt(5) - 1) / 2
    for _ in range(80):
        c, d = b - ratio * (b - a), a + ratio * (b - a)
        if f(c) < f(d):
            b = d
        else:
            a = c
    return (a + b) / 2


def _distinct(values: list[float], gap: float) -> list[float]:
    result: list[float] = []
    for v in sorted(values):
        if not result or v - result[-1] > gap:
            result.append(v)
    return result


def analyze(equation: Equation, x0: float, x1: float, params: Env | None = None) -> Analysis:
    """Étude numérique sur la fenêtre visible (et non une étude symbolique)."""

    def f(x: float) -> float:
        return equation.value(x, 0.0, params)

    count = 2000
    step = (x1 - x0) / count
    xs = [x0 + i * step for i in range(count + 1)]
    ys = [f(x) for x in xs]
    finite = [abs(y) for y in ys if not math.isnan(y)]
    scale = max(1.0, sorted(finite)[len(finite) // 2]) if finite else 1.0
    zeros, minima, maxima = [], [], []
    for i in range(1, count + 1):
        a, b = ys[i - 1], ys[i]
        if a == 0:
            zeros.append(xs[i - 1])
        if b == 0 and i == count:
            zeros.append(xs[i])
        if not math.isnan(a) and not math.isnan(b) and a * b < 0:
            root = _bisect(f, xs[i - 1], xs[i])
            if abs(f(root)) < 1e-6 * scale:  # écarte les pôles
                zeros.append(root)
        if i < count and not any(math.isnan(v) for v in ys[i - 1 : i + 2]):
            c = ys[i + 1]
            for sign, found in ((1, minima), (-1, maxima)):
                if (sign * b < sign * a and sign * b <= sign * c) and not (b == c == a):
                    x = _golden(lambda v, s=sign: s * f(v), xs[i - 1], xs[i + 1])
                    y = f(x)
                    if not math.isnan(y) and abs(y - b) <= 4 * abs(a - b) + abs(c - b) + 1e-12:
                        found.append((x, y))
                        if abs(y) < 1e-9 * scale:
                            zeros.append(x)
    if finite and max(finite) == 0:
        zeros = []
    start = f(0.0)
    return Analysis(
        zeros=tuple(_clean(z) for z in _distinct(zeros, step)),
        intercept=None if math.isnan(start) else _clean(start),
        minima=tuple((_clean(x), _clean(y)) for x, y in minima),
        maxima=tuple((_clean(x), _clean(y)) for x, y in maxima),
        parity=_parity(f, max(abs(x0), abs(x1))),
    )


def _clean(value: float) -> float:
    return 0.0 if abs(value) < 1e-7 else round(value, 6)


def _parity(f: Callable[[float], float], reach: float) -> str:
    even = odd = True
    tested = 0
    for i in range(1, 60):
        x = reach * i / 61.3
        a, b = f(x), f(-x)
        if math.isnan(a) != math.isnan(b):
            return "ni paire ni impaire"
        if math.isnan(a):
            continue
        tested += 1
        margin = 1e-9 * max(1.0, abs(a))
        even &= abs(a - b) <= margin
        odd &= abs(a + b) <= margin
    if not tested or (even and odd):
        return "paire et impaire" if tested else "indéterminée"
    return "paire" if even else "impaire" if odd else "ni paire ni impaire"
