"""Convertisseurs d'unités. Les devises utilisent des taux FICTIFS et fixes, sans réseau."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from .numbers import CTX, format_decimal


@dataclass(frozen=True, slots=True)
class Unit:
    """``valeur de base = valeur × factor + offset``."""

    name: str
    symbol: str
    factor: Decimal
    offset: Decimal = Decimal(0)


@dataclass(frozen=True, slots=True)
class UnitCategory:
    key: str
    title: str
    units: tuple[Unit, ...]
    default: tuple[int, int]
    allows_negative: bool = False
    note: str = ""


def _units(*rows: tuple[str, str, str]) -> tuple[Unit, ...]:
    return tuple(Unit(name, symbol, _number(factor)) for name, symbol, factor in rows)


def _number(text: str) -> Decimal:
    top, _, bottom = text.partition("/")
    return CTX.divide(Decimal(top), Decimal(bottom)) if bottom else Decimal(top)


CURRENCY_NOTE = "Taux fictifs et fixes, à usage pédagogique. Aucune connexion réseau."

CATEGORIES: tuple[UnitCategory, ...] = (
    UnitCategory(
        "currency",
        "Devise",
        _units(
            ("Europe - Euro", "€", "1"),
            ("États-Unis - Dollar", "$", "0.90"),
            ("Royaume-Uni - Livre", "£", "1.15"),
            ("Suisse - Franc", "CHF", "1.05"),
            ("Japon - Yen", "¥", "0.006"),
            ("Canada - Dollar", "$ CA", "0.65"),
            ("Tunisie - Dinar", "DT", "0.30"),
            ("Maroc - Dirham", "DH", "0.09"),
            ("Algérie - Dinar", "DA", "0.007"),
            ("Chine - Yuan", "¥ CN", "0.125"),
        ),
        (0, 1),
        note=CURRENCY_NOTE,
    ),
    UnitCategory(
        "volume",
        "Volume",
        _units(
            ("Millilitres", "ml", "0.001"),
            ("Centimètres cubes", "cm³", "0.001"),
            ("Litres", "l", "1"),
            ("Mètres cubes", "m³", "1000"),
            ("Cuillères à café (US)", "c. à c.", "0.00492892159375"),
            ("Cuillères à soupe (US)", "c. à s.", "0.01478676478125"),
            ("Onces liquides (US)", "fl oz", "0.0295735295625"),
            ("Tasses (US)", "tasses", "0.2365882365"),
            ("Pintes (US)", "pt", "0.473176473"),
            ("Quarts (US)", "qt", "0.946352946"),
            ("Gallons (US)", "gal", "3.785411784"),
            ("Pouces cubes", "in³", "0.016387064"),
            ("Pieds cubes", "ft³", "28.316846592"),
            ("Yards cubes", "yd³", "764.554857984"),
            ("Cuillères à café (RU)", "c. à c. RU", "0.00591938802083333333333"),
            ("Cuillères à soupe (RU)", "c. à s. RU", "0.0177581640625"),
            ("Onces liquides (RU)", "fl oz RU", "0.0284130625"),
            ("Pintes (RU)", "pt RU", "0.56826125"),
            ("Quarts (RU)", "qt RU", "1.1365225"),
            ("Gallons (RU)", "gal RU", "4.54609"),
        ),
        (0, 4),
    ),
    UnitCategory(
        "length",
        "Longueur",
        _units(
            ("Angströms", "Å", "1e-10"),
            ("Nanomètres", "nm", "1e-9"),
            ("Microns", "µm", "1e-6"),
            ("Millimètres", "mm", "0.001"),
            ("Centimètres", "cm", "0.01"),
            ("Mètres", "m", "1"),
            ("Kilomètres", "km", "1000"),
            ("Pouces", "in", "0.0254"),
            ("Pieds", "ft", "0.3048"),
            ("Yards", "yd", "0.9144"),
            ("Miles", "mi", "1609.344"),
            ("Milles marins", "nmi", "1852"),
        ),
        (4, 7),
    ),
    UnitCategory(
        "weight",
        "Poids et masse",
        _units(
            ("Carats", "ct", "0.0002"),
            ("Milligrammes", "mg", "1e-6"),
            ("Centigrammes", "cg", "1e-5"),
            ("Décigrammes", "dg", "1e-4"),
            ("Grammes", "g", "0.001"),
            ("Décagrammes", "dag", "0.01"),
            ("Hectogrammes", "hg", "0.1"),
            ("Kilogrammes", "kg", "1"),
            ("Tonnes métriques", "t", "1000"),
            ("Onces", "oz", "0.028349523125"),
            ("Livres", "lb", "0.45359237"),
            ("Stone", "st", "6.35029318"),
            ("Tonnes courtes (US)", "t US", "907.18474"),
            ("Tonnes longues (RU)", "t RU", "1016.0469088"),
        ),
        (7, 10),
    ),
    UnitCategory(
        "temperature",
        "Température",
        (
            Unit("Celsius", "°C", Decimal(1), Decimal("273.15")),
            Unit("Fahrenheit", "°F", _number("5/9"), _number("45967/180")),
            Unit("Kelvin", "K", Decimal(1)),
        ),
        (0, 1),
        allows_negative=True,
    ),
    UnitCategory(
        "energy",
        "Énergie",
        _units(
            ("Électronvolts", "eV", "1.602176634e-19"),
            ("Joules", "J", "1"),
            ("Kilojoules", "kJ", "1000"),
            ("Calories thermiques", "cal", "4.184"),
            ("Calories alimentaires", "kcal", "4184"),
            ("Pieds-livres", "ft·lb", "1.3558179483314004"),
            ("Unités thermiques britanniques", "BTU", "1055.05585262"),
            ("Kilowattheures", "kWh", "3600000"),
        ),
        (1, 4),
    ),
    UnitCategory(
        "area",
        "Surface",
        _units(
            ("Millimètres carrés", "mm²", "1e-6"),
            ("Centimètres carrés", "cm²", "1e-4"),
            ("Mètres carrés", "m²", "1"),
            ("Hectares", "ha", "10000"),
            ("Kilomètres carrés", "km²", "1000000"),
            ("Pouces carrés", "in²", "0.00064516"),
            ("Pieds carrés", "ft²", "0.09290304"),
            ("Yards carrés", "yd²", "0.83612736"),
            ("Acres", "ac", "4046.8564224"),
            ("Miles carrés", "mi²", "2589988.110336"),
        ),
        (2, 6),
    ),
    UnitCategory(
        "speed",
        "Vitesse",
        _units(
            ("Centimètres par seconde", "cm/s", "0.01"),
            ("Mètres par seconde", "m/s", "1"),
            ("Kilomètres par heure", "km/h", "1/3.6"),
            ("Pieds par seconde", "ft/s", "0.3048"),
            ("Miles par heure", "mph", "0.44704"),
            ("Nœuds", "kn", "1852/3600"),
            ("Mach", "M", "340.3"),
        ),
        (2, 4),
    ),
    UnitCategory(
        "time",
        "Heure",
        _units(
            ("Microsecondes", "µs", "1e-6"),
            ("Millisecondes", "ms", "0.001"),
            ("Secondes", "s", "1"),
            ("Minutes", "min", "60"),
            ("Heures", "h", "3600"),
            ("Jours", "j", "86400"),
            ("Semaines", "sem.", "604800"),
            ("Années", "a", "31557600"),
        ),
        (4, 3),
    ),
    UnitCategory(
        "power",
        "Puissance",
        _units(
            ("Watts", "W", "1"),
            ("Kilowatts", "kW", "1000"),
            ("Chevaux-vapeur (US)", "hp", "745.69987158227022"),
            ("Pieds-livres/minute", "ft·lb/min", "0.02259696580552334"),
            ("BTU/minute", "BTU/min", "17.584264210333333"),
        ),
        (1, 2),
    ),
    UnitCategory(
        "data",
        "Données",
        _units(
            ("Bits", "b", "1"),
            ("Octets", "o", "8"),
            ("Kilobits", "kb", "1000"),
            ("Kibibits", "Kib", "1024"),
            ("Kilo-octets", "ko", "8000"),
            ("Kibioctets", "Kio", "8192"),
            ("Mégabits", "Mb", "1e6"),
            ("Mébibits", "Mib", "1048576"),
            ("Mégaoctets", "Mo", "8e6"),
            ("Mébioctets", "Mio", "8388608"),
            ("Gigabits", "Gb", "1e9"),
            ("Gibibits", "Gib", "1073741824"),
            ("Gigaoctets", "Go", "8e9"),
            ("Gibioctets", "Gio", "8589934592"),
            ("Téraoctets", "To", "8e12"),
            ("Tébioctets", "Tio", "8796093022208"),
            ("Pétaoctets", "Po", "8e15"),
            ("Pébioctets", "Pio", "9007199254740992"),
        ),
        (12, 8),
    ),
    UnitCategory(
        "pressure",
        "Pression",
        _units(
            ("Atmosphères", "atm", "101325"),
            ("Bars", "bar", "100000"),
            ("Kilopascals", "kPa", "1000"),
            ("Millimètres de mercure", "mmHg", "133.322387415"),
            ("Pascals", "Pa", "1"),
            ("Livres par pouce carré", "psi", "6894.757293168361"),
        ),
        (0, 1),
    ),
    UnitCategory(
        "angle",
        "Angle",
        (
            Unit("Degrés", "°", Decimal(1)),
            Unit("Radians", "rad", Decimal("57.295779513082320876798154814105170332405472466564")),
            Unit("Grades", "gon", Decimal("0.9")),
        ),
        (0, 1),
        allows_negative=True,
    ),
)


def convert(value: Decimal, source: Unit, target: Unit) -> Decimal:
    base = CTX.add(CTX.multiply(value, source.factor), source.offset)
    result = CTX.divide(CTX.subtract(base, target.offset), target.factor)
    return Decimal(0) if abs(result) < Decimal("1e-40") else result


def format_result(value: Decimal, category: UnitCategory) -> str:
    if category.key == "currency":
        text = format_decimal(value.quantize(Decimal("0.01"), context=CTX), 15)
        whole, mark, cents = text.partition(",")
        return f"{whole},{cents.ljust(2, '0')}" if "e" not in text else text
    return format_decimal(value, 7 if abs(value) < 10**7 else 15)


def comparable(
    value: Decimal, category: UnitCategory, exclude: tuple[int, int], limit: int = 3
) -> list[str]:
    """Ligne « À peu près égal à » : les autres unités donnant les valeurs les plus lisibles."""
    if not value or category.key == "currency":
        return []
    source = category.units[exclude[0]]
    found = []
    for index, unit in enumerate(category.units):
        if index not in exclude:
            result = convert(value, source, unit)
            if result:
                distance = abs(result.adjusted() - (0 if abs(result) >= 1 else 3))
                found.append((distance, index, f"{format_decimal(result, 4)} {unit.symbol}"))
    return [text for _, _, text in sorted(found)[:limit]]
