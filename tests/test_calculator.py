from decimal import Decimal

import pytest

from silent_execution.calculator import functions as fn
from silent_execution.calculator.engine import (
    Base,
    ProgrammerCalculator,
    ScientificCalculator,
    ShiftMode,
    StandardCalculator,
    Word,
)
from silent_execution.calculator.numbers import (
    DIVIDE_BY_ZERO,
    INVALID,
    OVERFLOW,
    UNDEFINED,
    CalcError,
    format_decimal,
    parse_number,
)

OPS = {
    "+": "add",
    "-": "sub",
    "*": "mul",
    "/": "div",
    "^": "pow",
    "m": "mod",
    "&": "and",
    "|": "or",
    "x": "xor",
    "<": "lsh",
    ">": "rsh",
}
UNARY = {"q": "square", "r": "sqrt", "i": "reciprocal", "!": "factorial", "l": "log", "n": "ln"}


def press(calc, keys):
    for key in keys:
        if key in "0123456789ABCDEF":
            calc.digit(key)
        elif key in OPS:
            calc.binary(OPS[key])
        elif key in UNARY:
            calc.unary(UNARY[key])
        else:
            {
                "=": calc.equals,
                "(": calc.open_paren,
                ")": calc.close_paren,
                "~": calc.negate,
                "c": calc.clear_all,
                "z": calc.clear_entry,
                "b": calc.backspace,
                ".": getattr(calc, "point", None),
                "%": getattr(calc, "percent", None),
                "e": getattr(calc, "exponent", None),
            }[key]()
    return calc.display.replace("\u202f", " ")


@pytest.mark.parametrize(
    ("keys", "shown"),
    [
        ("2+3*4=", "20"),
        ("7*6=", "42"),
        ("0.1+0.2=", "0,3"),
        ("1/3=", "0,3333333333333333"),
        ("1/3*3=", "1"),
        ("5+=", "10"),
        ("5+3==", "11"),
        ("2+3=7=", "10"),
        ("5+*3=", "15"),
        ("200+10%=", "220"),
        ("200*10%=", "20"),
        ("50%", "0"),
        ("9r", "3"),
        ("5q", "25"),
        ("4i", "0,25"),
        ("5~", "-5"),
        ("5~~", "5"),
        ("123bb", "1"),
        ("1b", "0"),
        ("5+3z", "0"),
        ("5+3z2=", "7"),
        ("1234567.5", "1 234 567,5"),
        ("1..5", "1,5"),
        ("007", "7"),
        ("12345678901234567", "1 234 567 890 123 456"),
        ("2rq-2=", "0"),
        ("3=", "3"),
        ("9999999999999999+1=", "1,e+16"),
        ("1/3000=", "3,333333333333333e-4"),
        ("1/300=", "0,003333333333333333"),
        ("5+3=b", "8"),
        ("0~", "0"),
    ],
)
def test_standard(keys, shown):
    assert press(StandardCalculator(), keys) == shown


@pytest.mark.parametrize(
    ("keys", "message"),
    [("5/0=", DIVIDE_BY_ZERO), ("0/0=", UNDEFINED), ("5~r", INVALID), ("0i", DIVIDE_BY_ZERO)],
)
def test_standard_errors_and_recovery(keys, message):
    calc = StandardCalculator()
    assert press(calc, keys) == message
    assert press(calc, "+") == message
    assert press(calc, "7") == "7" and calc.error is None


def test_expression_trail():
    calc = StandardCalculator()
    press(calc, "5q+3")
    assert calc.expression == "sqr(5) +"
    press(calc, "=")
    assert calc.expression == "sqr(5) + 3 ="
    press(calc, "q")
    assert calc.expression == "sqr(28)" and calc.display == "784"


@pytest.mark.parametrize(
    ("keys", "shown"),
    [
        ("2+3*4=", "14"),
        ("2+3*4==", "56"),
        ("(2+3)*4=", "20"),
        ("2*(3+4=", "14"),
        ("2(3+4)=", "14"),
        ("(1+2)3=", "9"),
        ("2^10=", "1 024"),
        ("2^3^2=", "64"),
        ("17m5=", "2"),
        ("5~m3=", "1"),
        ("5!", "120"),
        ("1000l", "3"),
        ("1.5e3", "1,5e+3"),
        ("1.5e3=", "1 500"),
        ("2e3~=", "0,002"),
        (")", "0"),
        ("((2))=", "2"),
        ("0^0=", "1"),
        ("2*(3+4)==", "98"),
        ("2(3+1)q=", "32"),
        ("8^(1/3)-2=", "0"),
        ("2e3bb", "2,"),
    ],
)
def test_scientific(keys, shown):
    assert press(ScientificCalculator(), keys) == shown


def test_scientific_group_text():
    calc = ScientificCalculator()
    press(calc, "(1+2)q")
    assert calc.expression == "sqr( 1 + 2 )"


@pytest.mark.parametrize(
    ("name", "unit", "arg", "result"),
    [
        ("sin", "DEG", "30", "0.5"),
        ("cos", "DEG", "60", "0.5"),
        ("tan", "DEG", "45", "1"),
        ("sin", "DEG", "180", "0"),
        ("sin", "GRAD", "100", "1"),
        ("sec", "DEG", "60", "2"),
        ("csc", "DEG", "30", "2"),
        ("cot", "DEG", "45", "1"),
        ("asin", "DEG", "0.5", "30"),
        ("acos", "GRAD", "0", "100"),
        ("atan", "DEG", "1", "45"),
        ("asec", "DEG", "2", "60"),
        ("acsc", "DEG", "2", "30"),
        ("acot", "DEG", "1", "45"),
    ],
)
def test_trigonometry(name, unit, arg, result):
    value = fn.trig(name, Decimal(arg), fn.Angle(unit))
    assert format_decimal(value, 32) == result.replace(".", ",")


def test_trigonometry_edges():
    assert fn.trig("sin", fn.PI, fn.Angle.RAD) == 0
    for name, arg in (("tan", "90"), ("csc", "0"), ("asin", "2"), ("asec", "0.5"), ("sin", "1e50")):
        with pytest.raises(CalcError):
            fn.trig(name, Decimal(arg), fn.Angle.DEG)


@pytest.mark.parametrize("name", ["sinh", "tanh", "csch", "coth", "cosh", "sech"])
def test_hyperbolic_round_trip(name):
    value = Decimal("0.75")
    back = fn.hyperbolic("a" + name, fn.hyperbolic(name, value))
    assert abs(back - value) < Decimal("1e-40")


def test_extreme_values_do_not_hang():
    assert fn.hyperbolic("tanh", Decimal("-1e300")) == -1
    assert fn.hyperbolic("sech", Decimal("1e300")) == 0
    for call in (
        lambda: fn.hyperbolic("sinh", Decimal("1e300")),
        lambda: fn.exp(Decimal("1e300")),
        lambda: fn.factorial(Decimal(3249)),
        lambda: fn.ten_power(Decimal(10000)),
        lambda: fn.power(Decimal(9), Decimal("1e9")),
    ):
        with pytest.raises(CalcError, match=OVERFLOW):
            call()


def test_other_functions():
    assert format_decimal(fn.root(Decimal(-27), Decimal(3)), 32) == "-3"
    assert format_decimal(fn.log_base(Decimal(8), Decimal(2)), 32) == "3"
    assert fn.to_dms(Decimal("1.5")) == Decimal("1.3")
    assert format_decimal(fn.to_degrees(Decimal("-1.3")), 32) == "-1,5"
    assert format_decimal(fn.factorial(Decimal("0.5")), 10) == "0,8862269255"
    assert (fn.floor(Decimal("-1.5")), fn.ceiling(Decimal("1.2"))) == (-2, 2)
    assert 0 <= fn.random_number() < 1
    for call in (
        lambda: fn.factorial(Decimal(-1)),
        lambda: fn.ln(Decimal(0)),
        lambda: fn.log10(Decimal(-1)),
        lambda: fn.root(Decimal(-4), Decimal(2)),
        lambda: fn.log_base(Decimal(2), Decimal(1)),
        lambda: fn.hyperbolic("acosh", 0),
    ):
        with pytest.raises(CalcError):
            call()


def test_scientific_notation_and_angle_cycle():
    calc = ScientificCalculator()
    press(calc, "1500=")
    calc.scientific_notation = True
    assert calc.display == "1,5e+3"
    calc.cycle_angle()
    assert calc.angle is fn.Angle.RAD
    calc.constant(fn.PI)
    calc.trig("cos")
    assert calc.display == "-1,e+0"


# --- mémoire, historique, collage -------------------------------------------------------------
def test_memory():
    calc = StandardCalculator()
    press(calc, "5")
    calc.memory_store()
    press(calc, "3")
    calc.memory_add()
    calc.memory_add(sign=-1)
    calc.memory_add()
    assert calc.memory == [8]
    press(calc, "c2*")
    calc.memory_recall()
    assert press(calc, "=") == "16"
    calc.memory_store()
    calc.memory_clear(1)
    assert calc.memory == [16]
    calc.memory_clear()
    calc.memory_recall()
    assert calc.memory == [] and calc.display == "16"


def test_history_recall_and_limit():
    calc = StandardCalculator()
    press(calc, "2+3=c9*9=")
    calc.recall_history(1)
    assert calc.display == "5" and calc.expression == "2 + 3 ="
    assert press(calc, "+1=") == "6"
    for _ in range(30):
        press(calc, "1+1=")
    assert len(calc.history) == 20


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("1 234,5", "1234.5"),
        ("1,234.5", "1234.5"),
        ("1.234,5", "1234.5"),
        ("-3e5", "-300000"),
        ("abc", None),
        ("inf", None),
        ("NaN", None),
        ("1e99999", None),
    ],
)
def test_paste_parsing(text, value):
    assert parse_number(text) == (None if value is None else Decimal(value))


# --- programmeur ------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("keys", "shown"),
    [
        ("2+3*4=", "14"),
        ("7/2=", "3"),
        ("7~/2=", "-3"),
        ("7~m2=", "-1"),
        ("12&10=", "8"),
        ("12|3=", "15"),
        ("5x1=", "4"),
        ("1<4=", "16"),
        ("(1+2)*3=", "9"),
        ("1|2&2=", "3"),
    ],
)
def test_programmer(keys, shown):
    assert press(ProgrammerCalculator(), keys) == shown


def test_programmer_bases_and_words():
    calc = ProgrammerCalculator()
    press(calc, "255")
    assert [calc.in_base(calc.value, b) for b in Base] == ["FF", "255", "377", "1111 1111"]
    calc.set_word(Word.BYTE)
    assert calc.display == "-1"
    calc.set_base(Base.HEX)
    assert calc.display == "FF"
    assert press(calc, "c7F+1=") == "80" and calc.value == -128
    assert press(calc, "c123") == "12"
    calc.set_base(Base.BIN)
    assert press(calc, "c2101") == "0101"
    calc.set_base(Base.DEC)
    assert press(calc, "c128") == "12"


def test_programmer_bits_and_not():
    calc = ProgrammerCalculator()
    calc.set_word(Word.BYTE)
    calc.toggle_bit(7)
    assert calc.value == -128 and calc.bits() == [0] * 7 + [1]
    calc.toggle_bit(9)
    calc.bit_not()
    assert calc.display == "127" and calc.expression == "NOT(-128)"


def test_programmer_shifts():
    calc = ProgrammerCalculator()
    calc.set_word(Word.BYTE)

    def shifted(start, left, mode, keys=""):
        calc.clear_all()
        calc.shift_mode = mode
        calc.constant(start)
        calc.shift(left)
        press(calc, keys)
        return calc.value

    assert shifted(-128, False, ShiftMode.ARITHMETIC, "1=") == -64
    assert shifted(-128, False, ShiftMode.LOGICAL, "1=") == 64
    assert shifted(-127, True, ShiftMode.ROTATE) == 3
    assert shifted(1, False, ShiftMode.ROTATE) == -128
    assert shifted(-128, True, ShiftMode.ROTATE_CARRY) == 0
    assert shifted(0, True, ShiftMode.ROTATE_CARRY) == 1
    assert shifted(1, True, ShiftMode.ARITHMETIC, "8=") == 0 and calc.error == UNDEFINED


def test_programmer_errors_and_paste():
    calc = ProgrammerCalculator()
    assert press(calc, "5/0=") == DIVIDE_BY_ZERO
    assert press(calc, "c5m0=") == UNDEFINED
    calc.set_base(Base.HEX)
    assert calc.paste("ff ff") and calc.display == "FFFF"
    assert not calc.paste("xyz")
