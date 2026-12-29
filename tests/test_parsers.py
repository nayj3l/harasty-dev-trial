from datetime import date, datetime
from decimal import Decimal

import pytest

from apps.files.parsers import (
    ParseError,
    parse_au_date,
    parse_choice,
    parse_money,
    parse_text,
)

D = date(2025, 12, 31)


@pytest.mark.parametrize(
    "text",
    [
        "31/12/2025", "31-12-25", "31.12.2025", "31/12/25", "31 Dec 2025",
        "31 December 2025", "31 DEC 2025", " 31 dec 2025 ", "2025-12-31",
        "31/12/2025 ", "45657.0", "45657",
    ],
)
def test_date_text_formats(text):
    expected = date(2024, 12, 31) if text.startswith("45657") else D
    assert parse_au_date(text) == expected


def test_date_objects_and_serials():
    assert parse_au_date(datetime(2025, 12, 31, 13, 30)) == D
    assert parse_au_date(D) == D
    assert parse_au_date(45657) == date(2024, 12, 31)
    assert parse_au_date(45657.75) == date(2024, 12, 31)
    assert parse_au_date(1) == date(1899, 12, 31)


def test_day_first():
    assert parse_au_date("03/04/2025") == date(2025, 4, 3)


def test_two_digit_years_are_2000s():
    assert parse_au_date("01/02/99") == date(2099, 2, 1)
    assert parse_au_date("29/02/24") == date(2024, 2, 29)


def test_us_date_rejected_with_plain_message():
    with pytest.raises(ParseError) as exc:
        parse_au_date("12/31/2025")
    assert str(exc.value) == "'12/31/2025' isn't a valid date (use DD/MM/YYYY)"


@pytest.mark.parametrize(
    "bad", ["31/02/2025", "tomorrow", "31 Foo 2025", "1/2", "0", 0, -5, 2958466,
            True, 1e30, float("nan"), "99999999", [], "2025-13-01", 10**400, "9" * 400],
)
def test_bad_dates(bad):
    with pytest.raises(ParseError):
        parse_au_date(bad)


@pytest.mark.parametrize("blank", [None, "", "   "])
def test_blank_raises(blank):
    for fn in (parse_au_date, parse_money, parse_choice(["a"])):
        with pytest.raises(ParseError, match="is blank"):
            fn(blank)


def test_parse_errors_are_value_errors():
    assert issubclass(ParseError, ValueError)


def test_money_wrapper():
    assert parse_money("$1,234.5") == Decimal("1234.50")
    with pytest.raises(ParseError) as exc:
        parse_money("abc")
    assert "abc" in str(exc.value)
    assert exc.value.__cause__ is not None


def test_choice_case_and_space_insensitive():
    parse = parse_choice(["Small", "Medium"])
    assert parse(" sMALL ") == "Small"
    assert parse("small") == "Small"
    assert parse("MEDIUM") == "Medium"


def test_choice_matches_value_or_label_returns_value():
    parse = parse_choice([("red", "Red"), ("dg", "Dark Green")])
    assert parse("Red") == "red"
    assert parse("dark  green") == "dg"
    assert parse("DG") == "dg"


def test_choice_unknown_lists_labels():
    parse = parse_choice(["Red", "Green", "Blue"])
    with pytest.raises(ParseError) as exc:
        parse("Pink")
    assert str(exc.value) == "'Pink' isn't one of: Red, Green, Blue"


def test_choice_non_string_input():
    assert parse_choice(["1", "2"])(1) == "1"


def test_parse_text():
    assert parse_text("  hi  ") == "hi"
    assert parse_text(None) == ""
    assert parse_text(12) == "12"


def test_choice_grouped_choices_rejected():
    with pytest.raises(ValueError, match="grouped"):
        parse_choice([("Group", [("a", "A"), ("b", "B")])])
