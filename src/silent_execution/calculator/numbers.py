"""Arithmétique décimale de haute précision, affichage et saisie au format français."""

from __future__ import annotations

from decimal import (
    ROUND_HALF_UP,
    Context,
    Decimal,
    DivisionByZero,
    InvalidOperation,
    Overflow,
)

GROUP = "\u202f"  # espace fine insécable, séparateur de milliers de Windows en français
DECIMAL_MARK = ","
CTX = Context(
    prec=50,
    rounding=ROUND_HALF_UP,
    Emax=9999,
    Emin=-9999,
    traps=[Overflow, InvalidOperation, DivisionByZero],
)
ZERO = Decimal(0)

DIVIDE_BY_ZERO = "Impossible de diviser par zéro"
UNDEFINED = "Résultat indéfini"
INVALID = "Entrée non valide"
OVERFLOW = "Dépassement"


class CalcError(Exception):
    """Erreur affichée telle quelle sur l'écran de la calculatrice."""


def group_digits(digits: str, size: int = 3, separator: str = GROUP) -> str:
    head = len(digits) % size
    parts = [digits[:head]] if head else []
    parts += [digits[i : i + size] for i in range(head, len(digits), size)]
    return separator.join(parts)


def format_entry(entry: str) -> str:
    """Met en forme une saisie en cours sans perdre les zéros ni la virgule finale."""
    mantissa, _, exponent = entry.partition("e")
    sign = "-" if mantissa.startswith("-") else ""
    whole, dot, fraction = mantissa.lstrip("-").partition(".")
    text = sign + group_digits(whole) + (DECIMAL_MARK + fraction if dot else "")
    return f"{text}e{exponent}" if exponent else text


def format_decimal(value: Decimal, digits: int = 16, scientific: bool = False) -> str:
    """Arrondit à ``digits`` chiffres et choisit la notation comme la calculatrice Windows."""
    rounded = Context(prec=digits, rounding=ROUND_HALF_UP, Emax=99999, Emin=-99999).plus(value)
    if not rounded:
        return "0,e+0" if scientific else "0"
    sign, raw, exponent = rounded.as_tuple()
    text = "".join(map(str, raw))
    magnitude = len(text) + int(exponent) - 1
    text = text.rstrip("0")
    prefix = "-" if sign else ""
    leading_zeros = -magnitude - 1
    if (
        scientific
        or magnitude >= digits
        or (leading_zeros > 2 and leading_zeros + len(text) > digits)
    ):
        return f"{prefix}{text[0]}{DECIMAL_MARK}{text[1:]}e{magnitude:+d}"
    if magnitude < 0:
        return f"{prefix}0{DECIMAL_MARK}{'0' * leading_zeros}{text}"
    whole = text[: magnitude + 1].ljust(magnitude + 1, "0")
    fraction = text[magnitude + 1 :]
    return prefix + group_digits(whole) + (DECIMAL_MARK + fraction if fraction else "")


def parse_number(text: str) -> Decimal | None:
    """Lit un nombre collé, au format français ou anglais. ``None`` s'il est illisible."""
    cleaned = "".join(text.split()).replace("\u2212", "-")
    if "," in cleaned and "." in cleaned:
        thousands = "," if cleaned.rfind(".") > cleaned.rfind(",") else "."
        cleaned = cleaned.replace(thousands, "")
    cleaned = cleaned.replace(",", ".")
    try:
        value = Decimal(cleaned)
        return CTX.plus(value) if value.is_finite() else None
    except (InvalidOperation, Overflow):
        return None
