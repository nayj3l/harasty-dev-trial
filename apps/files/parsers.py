"""Cell parsers for imports. Each raises ParseError with a message safe to show users.

Parsing is explicit (regex plus date()) rather than strptime, so month names
work the same on every operating system and locale.
"""

import math
import re
from datetime import date, datetime, timedelta

from apps.money import MoneyError
from apps.money import parse_money as _parse_money


class ParseError(ValueError):
    """A cell value could not be read."""


_MONTHS = {
    name: number
    for number, names in enumerate(
        [
            ("jan", "january"), ("feb", "february"), ("mar", "march"),
            ("apr", "april"), ("may",), ("jun", "june"), ("jul", "july"),
            ("aug", "august"), ("sep", "sept", "september"), ("oct", "october"),
            ("nov", "november"), ("dec", "december"),
        ],
        start=1,
    )
    for name in names
}

_EXCEL_EPOCH = date(1899, 12, 30)
_MAX_SERIAL = 2958465  # 31 Dec 9999

_NUMERIC = re.compile(r"^\d+(?:\.\d+)?$")
_ISO = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_DAY_FIRST = re.compile(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})$")
_NAMED = re.compile(r"^(\d{1,2})[ -]([A-Za-z]+)[ -](\d{4}|\d{2})$")


def _is_blank(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _year(text: str) -> int:
    # Two-digit years always mean 2000-2099: right for purchase dates.
    return 2000 + int(text) if len(text) == 2 else int(text)


def _build(year: int, month: int, day: int, original) -> date:
    try:
        return date(year, month, day)
    except ValueError:
        raise ParseError(f"{original!r} isn't a valid date (use DD/MM/YYYY)") from None


def _from_serial(number: float, original) -> date:
    if isinstance(number, float) and not math.isfinite(number):
        raise ParseError(f"{original!r} isn't a valid date (use DD/MM/YYYY)")
    # Int-vs-int comparison never converts a huge int to float.
    if not 1 <= number < _MAX_SERIAL + 1:
        raise ParseError(f"{original!r} isn't a valid date (use DD/MM/YYYY)")
    return _EXCEL_EPOCH + timedelta(days=int(number))


def parse_au_date(value) -> date:
    """Read a day-first date: 31/12/2025, 31-12-25, 31.12.2025, 31 Dec 2025,
    31 December 2025, ISO 2025-12-31, date/datetime objects, or an Excel
    serial number (int, float or numeric text). Two-digit years mean 2000-2099."""
    if _is_blank(value):
        raise ParseError("is blank")
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, bool):
        raise ParseError(f"{value!r} isn't a valid date (use DD/MM/YYYY)")
    if isinstance(value, (int, float)):
        return _from_serial(value, value)
    if not isinstance(value, str):
        raise ParseError(f"{value!r} isn't a valid date (use DD/MM/YYYY)")

    text = value.strip()
    if _NUMERIC.match(text):
        return _from_serial(float(text), text)
    if match := _ISO.match(text):
        return _build(int(match[1]), int(match[2]), int(match[3]), text)
    if match := _DAY_FIRST.match(text):
        return _build(_year(match[3]), int(match[2]), int(match[1]), text)
    if match := _NAMED.match(text):
        month = _MONTHS.get(match[2].lower())
        if month:
            return _build(_year(match[3]), month, int(match[1]), text)
    raise ParseError(f"{text!r} isn't a valid date (use DD/MM/YYYY)")


def parse_money(value):
    """Same as apps.money.parse_money, but raises ParseError."""
    if _is_blank(value):
        raise ParseError("is blank")
    try:
        return _parse_money(value)
    except MoneyError as exc:
        raise ParseError(f"{value!r} isn't a valid amount of money") from exc


def _norm(value) -> str:
    return " ".join(str(value).split()).casefold()


def parse_choice(choices):
    """Build a parser for a list of strings or Django (value, label) pairs.

    Matches values and labels ignoring case and extra spaces; returns the value."""
    pairs = [c if isinstance(c, (tuple, list)) else (c, c) for c in choices]
    lookup = {}
    for stored, label in pairs:
        lookup.setdefault(_norm(label), stored)
    for stored, _label in pairs:
        lookup.setdefault(_norm(stored), stored)
    for _stored, label in pairs:
        if isinstance(label, (list, tuple)):
            raise ValueError("parse_choice does not support grouped choices")
    allowed = ", ".join(str(label) for _, label in pairs)

    def parse(value):
        if _is_blank(value):
            raise ParseError("is blank")
        try:
            return lookup[_norm(value)]
        except KeyError:
            raise ParseError(f"{str(value).strip()!r} isn't one of: {allowed}") from None

    return parse


def parse_text(value) -> str:
    """Trimmed text; None becomes an empty string."""
    return "" if value is None else str(value).strip()
