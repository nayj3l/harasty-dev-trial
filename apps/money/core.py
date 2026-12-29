"""Money parsing, GST and formatting. All results use 2 decimal places, half-up."""

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")
GST_DIVISOR = Decimal("11")  # GST is 10%, so GST is 1/11 of a GST-inclusive price

_NUMBER = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?|\.[0-9]+"
_PATTERN = re.compile(
    rf"^(?P<pre>-)?\s*(?:\$|AUD)?\s*(?P<mid>-)?\s*(?P<num>{_NUMBER})\s*(?:AUD)?$",
    re.IGNORECASE,
)


class MoneyError(ValueError):
    """Raised when a value cannot be read as an amount of money."""


def _quantise(amount: Decimal) -> Decimal:
    try:
        return amount.quantize(CENT, rounding=ROUND_HALF_UP)
    except InvalidOperation:
        raise MoneyError(f"Amount too large: {amount!r}") from None


def parse_money(value) -> Decimal:
    """Turn user input into a Decimal rounded to cents (half-up).

    Accepted: int, float (via str), Decimal, or text such as "1234",
    "1,234.5", "$1,234.50", "$ 1,234.50", " AUD 99 ", "99 AUD", "-12.50"
    and "(12.00)" (brackets mean negative). Commas must be thousands
    separators. Spaces are allowed around the number and after the "$" or
    "AUD", but not inside the digits. A decimal comma ("234,00") is rejected.
    None, blank text, booleans and anything else raise MoneyError.
    """
    if value is None or isinstance(value, bool):
        raise MoneyError(f"Not an amount: {value!r}")
    if isinstance(value, Decimal):
        amount = value
    elif isinstance(value, (int, float)):
        amount = _decimal(str(value), value)
    elif isinstance(value, str):
        amount = _from_text(value)
    else:
        raise MoneyError(f"Not an amount: {value!r}")
    if not amount.is_finite():
        raise MoneyError(f"Not an amount: {value!r}")
    return _quantise(amount)


def _decimal(text: str, original) -> Decimal:
    try:
        return Decimal(text)
    except InvalidOperation:
        raise MoneyError(f"Not an amount: {original!r}") from None


def _from_text(text: str) -> Decimal:
    s = text.strip()
    negative = False
    if s.startswith("(") and s.endswith(")"):
        negative = True
        s = s[1:-1].strip()
    match = _PATTERN.match(s)
    if not match:
        raise MoneyError(f"Not an amount: {text!r}")
    amount = Decimal(match["num"].replace(",", ""))
    if negative != bool(match["pre"] or match["mid"]):
        amount = -amount
    return amount


def gst_from_inclusive(amount: Decimal) -> Decimal:
    """The GST part of a GST-inclusive amount (1/11th)."""
    return _quantise(Decimal(amount) / GST_DIVISOR)


def ex_gst(amount: Decimal) -> Decimal:
    """A GST-inclusive amount with the GST taken out."""
    amount = _quantise(Decimal(amount))
    return amount - gst_from_inclusive(amount)


def format_aud(amount: Decimal) -> str:
    """Format as $1,234.50 (negatives as -$12.00)."""
    amount = _quantise(Decimal(amount))
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"
