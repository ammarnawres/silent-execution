import math
from datetime import date
from decimal import Decimal

import pytest

from silent_execution.calculator import converters, dates, graphing
from silent_execution.calculator.converters import CATEGORIES, convert, format_result


# --- dates ------------------------------------------------------------------------------------
def test_date_difference():
    gap = dates.difference(date(2026, 12, 27), date(2025, 9, 15))
    assert gap.describe() == "1 an, 3 mois, 1 semaine, 5 jours" and gap.total_days == 468
    assert dates.difference(date(2026, 1, 1), date(2026, 1, 1)).describe() == "Mêmes dates"
    end_of_month = dates.difference(date(2024, 1, 31), date(2024, 2, 29))
    assert (end_of_month.months, end_of_month.days) == (1, 0)


def test_date_shift():
    assert dates.shift(date(2024, 1, 31), months=1) == date(2024, 2, 29)
    assert dates.shift(date(2024, 2, 29), years=1) == date(2025, 2, 28)
    assert dates.shift(date(2026, 1, 1), days=1, sign=-1) == date(2025, 12, 31)
    for options in ({"years": 9000}, {"days": 10**9}):
        with pytest.raises(ValueError, match="hors limites"):
            dates.shift(date(2026, 1, 1), **options)


# --- convertisseurs ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("key", "value", "source", "target", "shown"),
    [
        ("temperature", "100", "°C", "°F", "212"),
        ("temperature", "-40", "°F", "°C", "-40"),
        ("temperature", "0", "K", "°C", "-273,15"),
        ("length", "1", "in", "cm", "2,54"),
        ("length", "1", "mi", "km", "1,609344"),
        ("weight", "1", "kg", "lb", "2,204623"),
        ("speed", "36", "km/h", "m/s", "10"),
        ("data", "1", "Gio", "Mio", "1\u202f024"),
        ("angle", "180", "°", "rad", "3,141593"),
        ("time", "1", "j", "h", "24"),
        ("volume", "1", "gal", "l", "3,785412"),
        ("pressure", "1", "atm", "bar", "1,01325"),
        ("energy", "1", "kWh", "kJ", "3\u202f600"),
        ("area", "1", "ha", "m²", "10\u202f000"),
        ("power", "1", "hp", "W", "745,6999"),
        ("currency", "10", "€", "$", "11,11"),
    ],
)
def test_conversions(key, value, source, target, shown):
    category = next(c for c in CATEGORIES if c.key == key)
    units = {u.symbol: u for u in category.units}
    result = convert(Decimal(value), units[source], units[target])
    assert format_result(result, category) == shown


@pytest.mark.parametrize("category", CATEGORIES, ids=lambda c: c.key)
def test_every_unit_round_trips(category):
    assert len({u.symbol for u in category.units}) == len(category.units)
    reference = category.units[0]
    for unit in category.units:
        there = convert(Decimal(7), reference, unit)
        assert abs(convert(there, unit, reference) - 7) < Decimal("1e-30")


def test_currency_is_labelled_as_fictional():
    assert "fictifs" in CATEGORIES[0].note


def test_comparable_values():
    length = next(c for c in CATEGORIES if c.key == "length")
    shown = converters.comparable(Decimal(100), length, (4, 7))
    assert len(shown) == 3 and "1 m" in shown
    assert converters.comparable(Decimal(0), length, (4, 7)) == []


# --- graphiques -------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("text", "x", "expected"),
    [
        ("x^2", 3, 9),
        ("y = 2x+1", 2, 5),
        ("-x^2", 3, -9),
        ("2^-x", 1, 0.5),
        ("sin(pi x)", 0.5, 1),
        ("|x-3|", 1, 2),
        ("2|x|", -4, 8),
        ("√(x)", 9, 3),
        ("x²+x³", 2, 12),
        ("ln(e^x)", 2, 2),
        ("3(x+1)(x-1)", 2, 9),
        ("1,5x", 2, 3),
        ("2^3^2", 0, 512),
        ("6/2x", 1, 3),
        ("πx", 1, math.pi),
        ("|x|+|x-1|", 3, 5),
        ("xsin(x)", 0, 0),
    ],
)
def test_expression_values(text, x, expected):
    equation = graphing.parse_equation(text)
    assert equation.explicit and equation.value(x) == pytest.approx(expected)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "x+",
        "(x",
        "x)",
        "x=y=1",
        "@",
        "sin",
        "x+y",
        "*x",
        "=",
        "|x",
        "1..2",
        "x" * 300,
        "(" * 190,
    ],
)
def test_invalid_equations(text):
    with pytest.raises(graphing.GraphError):
        graphing.parse_equation(text)


def test_code_is_never_executed():
    with pytest.raises(graphing.GraphError):
        graphing.parse_equation("__import__('os')")


def test_undefined_points_and_parameters():
    assert math.isnan(graphing.parse_equation("1/x").value(0))
    assert math.isnan(graphing.parse_equation("(-1)^x").value(0.5))
    line = graphing.parse_equation("a x + b")
    assert line.parameters == ("a", "b") and line.value(2, params={"a": 3, "b": 1}) == 7


def test_sampling_cuts_poles_but_not_steep_curves():
    assert len(graphing.sample(graphing.parse_equation("1/x"), -10.01, 10, 20)) == 2
    assert len(graphing.sample(graphing.parse_equation("x^5"), -10, 10, 20)) == 1
    assert len(graphing.sample(graphing.parse_equation("floor(x)"), -2.5, 2.5, 0.5)) == 6


def test_implicit_circle_and_inequality():
    circle = graphing.parse_equation("x^2 + y^2 = 4")
    assert not circle.explicit
    grid = graphing.implicit_grid(circle, -3, 3, -3, 3, 60, 60)
    lines = graphing.contour(grid, -3, 3, -3, 3)
    assert lines
    assert all(abs(math.hypot(*p) - 2) < 0.01 for line in lines for p in line)
    above = graphing.parse_equation("y > x")
    assert above.holds(above.value(0, 1)) and not above.holds(above.value(1, 0))


def test_analysis():
    study = graphing.analyze(graphing.parse_equation("x^2-4"), -10, 10)
    assert study.zeros == (-2, 2) and study.intercept == -4 and study.parity == "paire"
    assert study.minima == ((0, -4),) and study.maxima == ()
    tangent = graphing.analyze(graphing.parse_equation("(x-1)^2"), -10, 10)
    assert tangent.zeros == (1,)
    inverse = graphing.analyze(graphing.parse_equation("1/x"), -10.01, 10)
    assert inverse.zeros == () and inverse.intercept is None and inverse.parity == "impaire"
    assert graphing.analyze(graphing.parse_equation("ln(x)"), -5, 5).parity == "ni paire ni impaire"
