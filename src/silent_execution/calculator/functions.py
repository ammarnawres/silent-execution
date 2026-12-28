"""Opérations et fonctions mathématiques (Decimal, avec mpmath pour les transcendantes)."""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from decimal import Decimal, DivisionByZero, InvalidOperation, Overflow
from enum import StrEnum
from functools import wraps

from mpmath import mp

from .numbers import CTX, DIVIDE_BY_ZERO, INVALID, OVERFLOW, UNDEFINED, ZERO, CalcError

WORK_DIGITS = 70
NOISE = Decimal("1e-45")


class Angle(StrEnum):
    DEG = "DEG"
    RAD = "RAD"
    GRAD = "GRAD"


HALF_TURN = {Angle.DEG: Decimal(180), Angle.GRAD: Decimal(200)}


def guarded(function: Callable[..., Decimal]) -> Callable[..., Decimal]:
    """Traduit les signaux arithmétiques en messages de calculatrice."""

    @wraps(function)
    def wrapper(*args: object) -> Decimal:
        try:
            return CTX.plus(function(*args))
        except Overflow:
            raise CalcError(OVERFLOW) from None
        except DivisionByZero:
            raise CalcError(DIVIDE_BY_ZERO) from None
        except (InvalidOperation, ValueError):
            raise CalcError(INVALID) from None

    return wrapper


def _via_mp(function: Callable, value: Decimal) -> Decimal:
    with mp.workdps(WORK_DIGITS):
        result = function(mp.mpf(str(value)))
        if isinstance(result, mp.mpc) or not mp.isfinite(result):
            raise CalcError(INVALID)
        return Decimal(mp.nstr(result, 55))


def _settle(result: Decimal, *operands: Decimal) -> Decimal:
    """Efface le résidu d'arrondi d'une soustraction de valeurs égales (√2² − 2 = 0)."""
    scale = max(abs(x) for x in operands)
    return ZERO if result and abs(result) < CTX.multiply(scale, NOISE) else result


# --- deux opérandes ----------------------------------------------------------------------------
@guarded
def add(a: Decimal, b: Decimal) -> Decimal:
    return _settle(CTX.add(a, b), a, b)


@guarded
def subtract(a: Decimal, b: Decimal) -> Decimal:
    return _settle(CTX.subtract(a, b), a, b)


@guarded
def multiply(a: Decimal, b: Decimal) -> Decimal:
    return CTX.multiply(a, b)


@guarded
def divide(a: Decimal, b: Decimal) -> Decimal:
    if not b:
        raise CalcError(DIVIDE_BY_ZERO if a else UNDEFINED)
    return CTX.divide(a, b)


@guarded
def modulo(a: Decimal, b: Decimal) -> Decimal:
    """Reste du signe du diviseur, comme la touche « mod » du mode scientifique."""
    if not b:
        raise CalcError(UNDEFINED)
    if a and b and a.adjusted() - b.adjusted() > 45:
        raise CalcError(INVALID)
    rest = CTX.remainder(a, b)
    return CTX.add(rest, b) if rest and (rest < 0) != (b < 0) else rest


@guarded
def power(a: Decimal, b: Decimal) -> Decimal:
    if not b:
        return Decimal(1)
    if not a:
        if b < 0:
            raise CalcError(DIVIDE_BY_ZERO)
        return ZERO
    return CTX.power(a, b)


@guarded
def root(a: Decimal, n: Decimal) -> Decimal:
    """Racine n-ième de a, réelle quand n est un entier impair et a négatif."""
    if not n:
        raise CalcError(INVALID)
    if a < 0:
        if n != n.to_integral_value() or CTX.remainder(n, Decimal(2)) == 0:
            raise CalcError(INVALID)
        return -root(-a, n)
    return power(a, CTX.divide(Decimal(1), n))


@guarded
def log_base(a: Decimal, base: Decimal) -> Decimal:
    if a <= 0 or base <= 0 or base == 1:
        raise CalcError(INVALID)
    return CTX.divide(CTX.ln(a), CTX.ln(base))


@guarded
def with_exponent(a: Decimal, b: Decimal) -> Decimal:
    return CTX.multiply(a, CTX.power(Decimal(10), b))


# --- un opérande -------------------------------------------------------------------------------
def reciprocal(x: Decimal) -> Decimal:
    if not x:
        raise CalcError(DIVIDE_BY_ZERO)
    return divide(Decimal(1), x)


@guarded
def square(x: Decimal) -> Decimal:
    return CTX.multiply(x, x)


@guarded
def cube(x: Decimal) -> Decimal:
    return CTX.multiply(CTX.multiply(x, x), x)


@guarded
def square_root(x: Decimal) -> Decimal:
    if x < 0:
        raise CalcError(INVALID)
    return CTX.sqrt(x)


def cube_root(x: Decimal) -> Decimal:
    return root(x, Decimal(3))


@guarded
def factorial(x: Decimal) -> Decimal:
    if x > 3248:
        raise CalcError(OVERFLOW)
    if x == x.to_integral_value():
        if x < 0:
            raise CalcError(INVALID)
        return Decimal(math.factorial(int(x)))
    if x < -1000:
        raise CalcError(INVALID)
    return _via_mp(lambda v: mp.gamma(v + 1), x)


@guarded
def log10(x: Decimal) -> Decimal:
    if x <= 0:
        raise CalcError(INVALID)
    return CTX.log10(x)


@guarded
def ln(x: Decimal) -> Decimal:
    if x <= 0:
        raise CalcError(INVALID)
    return CTX.ln(x)


@guarded
def exp(x: Decimal) -> Decimal:
    return CTX.exp(x)


def ten_power(x: Decimal) -> Decimal:
    return power(Decimal(10), x)


def two_power(x: Decimal) -> Decimal:
    return power(Decimal(2), x)


@guarded
def floor(x: Decimal) -> Decimal:
    return x.to_integral_value(rounding="ROUND_FLOOR")


@guarded
def ceiling(x: Decimal) -> Decimal:
    return x.to_integral_value(rounding="ROUND_CEILING")


@guarded
def absolute(x: Decimal) -> Decimal:
    return abs(x)


@guarded
def to_dms(x: Decimal) -> Decimal:
    """Degrés décimaux vers D,MMSS."""
    size = CTX.multiply(abs(x), Decimal(3600))
    minutes, seconds = divmod(size, 60)
    degrees, minutes = divmod(minutes, 60)
    result = degrees + minutes / 100 + CTX.divide(seconds, Decimal(10000))
    return result.copy_sign(x)


@guarded
def to_degrees(x: Decimal) -> Decimal:
    """D,MMSS vers degrés décimaux."""
    size = abs(x)
    degrees = int(size)
    rest = (size - degrees) * 100
    minutes = int(rest)
    seconds = (rest - minutes) * 100
    result = degrees + CTX.divide(CTX.add(Decimal(minutes * 60), seconds), Decimal(3600))
    return result.copy_sign(x)


def random_number() -> Decimal:
    return Decimal(random.randrange(10**32)).scaleb(-32)


with mp.workdps(WORK_DIGITS):
    PI = CTX.plus(Decimal(mp.nstr(mp.pi, 60)))
    E = CTX.plus(Decimal(mp.nstr(mp.e, 60)))


# --- trigonométrie -----------------------------------------------------------------------------
def _sin_cos(x: Decimal, unit: Angle) -> tuple[Decimal, Decimal]:
    if abs(x) > Decimal("1e40"):
        raise CalcError(INVALID)
    if unit is Angle.RAD:
        sine, cosine = _via_mp(mp.sin, x), _via_mp(mp.cos, x)
    else:
        half = HALF_TURN[unit]
        turns = CTX.remainder(x, 2 * half)
        sine = _via_mp(lambda v: mp.sinpi(v / int(half)), turns)
        cosine = _via_mp(lambda v: mp.cospi(v / int(half)), turns)
    if abs(x) > Decimal("1e-20"):  # sin(π) vaut 0 malgré π tronqué à 50 chiffres
        sine = ZERO if abs(sine) < NOISE else sine
    cosine = ZERO if abs(cosine) < NOISE else cosine
    return sine, cosine


def _to_unit(radians: Decimal, unit: Angle) -> Decimal:
    if unit is Angle.RAD:
        return radians
    return CTX.divide(CTX.multiply(radians, HALF_TURN[unit]), PI)


def _quotient(a: Decimal, b: Decimal) -> Decimal:
    if not b:
        raise CalcError(INVALID)
    return CTX.divide(a, b)


@guarded
def trig(name: str, x: Decimal, unit: Angle) -> Decimal:
    """``sin cos tan sec csc cot`` et leurs réciproques préfixées par ``a``."""
    one = Decimal(1)
    if name.startswith("a"):
        if name == "acot":
            base = _via_mp(lambda v: mp.pi / 2 - mp.atan(v), x)
        elif name in ("asec", "acsc"):
            if abs(x) < 1:
                raise CalcError(INVALID)
            base = _via_mp(lambda v: (mp.acos if name == "asec" else mp.asin)(1 / v), x)
        else:
            if name != "atan" and abs(x) > 1:
                raise CalcError(INVALID)
            base = _via_mp(getattr(mp, name), x)
        return _to_unit(base, unit)
    sine, cosine = _sin_cos(x, unit)
    return {
        "sin": lambda: sine,
        "cos": lambda: cosine,
        "tan": lambda: _quotient(sine, cosine),
        "csc": lambda: _quotient(one, sine),
        "sec": lambda: _quotient(one, cosine),
        "cot": lambda: _quotient(cosine, sine),
    }[name]()


@guarded
def hyperbolic(name: str, x: Decimal) -> Decimal:
    """``sinh cosh tanh sech csch coth`` et leurs réciproques préfixées par ``a``."""
    if name.startswith("a"):
        if name in ("asech", "acsch", "acoth"):
            if not x:
                raise CalcError(INVALID)
            name, x = {"asech": "acosh", "acsch": "asinh", "acoth": "atanh"}[name], reciprocal(x)
        if (name == "acosh" and x < 1) or (name == "atanh" and abs(x) >= 1):
            raise CalcError(INVALID)
        return _via_mp(getattr(mp, name), x)
    if abs(x) > 23100:
        if name in ("tanh", "coth"):
            return Decimal(1).copy_sign(x)
        if name in ("sech", "csch"):
            return ZERO
        raise CalcError(OVERFLOW)
    if name in ("sinh", "cosh", "tanh"):
        return _via_mp(getattr(mp, name), x)
    denominator = _via_mp(getattr(mp, {"sech": "cosh", "csch": "sinh", "coth": "tanh"}[name]), x)
    return _quotient(Decimal(1), denominator)
