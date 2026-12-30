"""Duplicate key and text normalising for the equipment register."""

from datetime import date, datetime


def collapse(value) -> str:
    return " ".join(str(value or "").split()).casefold()


def duplicate_key(name, purchase_date, location) -> tuple:
    if isinstance(purchase_date, datetime):
        purchase_date = purchase_date.date()
    if isinstance(purchase_date, date):
        stamp = purchase_date.isoformat()
    else:
        stamp = str(purchase_date or "")
    return (collapse(name), stamp, collapse(location))
