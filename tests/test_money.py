from decimal import Decimal

import pytest
from django.template import Context, Template

from apps.money import (
    MoneyError,
    ex_gst,
    format_aud,
    gst_from_inclusive,
    parse_money,
)

D = Decimal


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("$1,234.50", D("1234.50")),
        ("1234", D("1234.00")),
        ("1,234.5", D("1234.50")),
        (" AUD 99 ", D("99.00")),
        ("99 AUD", D("99.00")),
        ("$ 1,234.50", D("1234.50")),
        ("(12.00)", D("-12.00")),
        ("-12.50", D("-12.50")),
        ("0.005", D("0.01")),
        (1234.5, D("1234.50")),
        (1234, D("1234.00")),
        (D("12.345"), D("12.35")),
    ],
)
def test_parse_money_accepts(raw, expected):
    result = parse_money(raw)
    assert result == expected
    assert result.as_tuple().exponent == -2


@pytest.mark.parametrize(
    "raw",
    ["$ 1 234,00", "234,00", "", "   ", None, "abc", True, "1.2.3", "$", "NaN", "()"],
)
def test_parse_money_rejects(raw):
    with pytest.raises(MoneyError):
        parse_money(raw)


def test_money_error_is_value_error():
    assert issubclass(MoneyError, ValueError)


def test_gst_helpers():
    assert gst_from_inclusive(D("110.00")) == D("10.00")
    assert ex_gst(D("110.00")) == D("100.00")
    assert gst_from_inclusive(D("99.99")) == D("9.09")
    assert ex_gst(D("99.99")) == D("90.90")


def test_format_aud():
    assert format_aud(D("1234.5")) == "$1,234.50"
    assert format_aud(D("-12")) == "-$12.00"
    assert format_aud(D("0")) == "$0.00"


def render(value):
    return Template("{% load money %}{{ x|aud }}").render(Context({"x": value}))


def test_aud_filter():
    assert render(D("1234.5")) == "$1,234.50"


def test_aud_filter_tolerates_bad_values():
    assert render(None) == ""
    assert render("n/a") == "n/a"


@pytest.mark.parametrize("raw", ["9" * 30, D("1e30"), 1e30, "١٢٣", "１２３"])
def test_parse_money_rejects_huge_and_non_ascii(raw):
    with pytest.raises(MoneyError):
        parse_money(raw)


def test_huge_values_do_not_crash_helpers():
    big = D("1e30")
    for fn in (format_aud, gst_from_inclusive, ex_gst):
        with pytest.raises(MoneyError):
            fn(big)
    assert render(big) == "1" + "0" * 30
    assert render("9" * 30) == "9" * 30
