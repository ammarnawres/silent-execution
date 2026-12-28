"""Calcul de la date : écart entre deux dates, ajout et soustraction."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True, slots=True)
class DateGap:
    years: int
    months: int
    weeks: int
    days: int
    total_days: int

    def describe(self) -> str:
        if not self.total_days:
            return "Mêmes dates"
        parts = [
            f"{amount} {one if amount == 1 else many}"
            for amount, one, many in (
                (self.years, "an", "ans"),
                (self.months, "mois", "mois"),
                (self.weeks, "semaine", "semaines"),
                (self.days, "jour", "jours"),
            )
            if amount
        ]
        return ", ".join(parts)


def shift_months(start: date, months: int) -> date:
    """Décale d'un nombre de mois, en ramenant au dernier jour du mois si nécessaire."""
    index = start.year * 12 + start.month - 1 + months
    year, month = divmod(index, 12)
    if not date.min.year <= year <= date.max.year:
        raise ValueError("Date hors limites")
    day = min(start.day, calendar.monthrange(year, month + 1)[1])
    return date(year, month + 1, day)


def difference(first: date, second: date) -> DateGap:
    start, end = sorted((first, second))
    months = (end.year - start.year) * 12 + end.month - start.month
    if shift_months(start, months) > end:
        months -= 1
    rest = (end - shift_months(start, months)).days
    return DateGap(months // 12, months % 12, rest // 7, rest % 7, (end - start).days)


def shift(start: date, *, years: int = 0, months: int = 0, days: int = 0, sign: int = 1) -> date:
    """Ajoute (``sign=1``) ou soustrait (``sign=-1``). ``ValueError`` hors du calendrier."""
    try:
        return shift_months(start, sign * (years * 12 + months)) + timedelta(days=sign * days)
    except OverflowError:
        raise ValueError("Date hors limites") from None
