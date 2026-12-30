from django.utils import timezone

from apps.files.importing import Column, ImportSpec
from apps.files.parsers import parse_au_date, parse_choice, parse_money, parse_text

from .matching import duplicate_key
from .models import Equipment


def _blank_to_in_use(value):
    return parse_choice(Equipment.STATUS_CHOICES)(value)


class RowChecker:
    """Validate one parsed row. Tracks duplicates inside the file, in file order."""

    def __init__(self):
        self.seen: set[tuple] = set()

    def __call__(self, values, team):
        errors = []
        if not values.get("status"):
            values["status"] = Equipment.STATUS_IN_USE
        if values.get("location") is None:
            values["location"] = ""
        price = values.get("purchase_price")
        if price is not None and price <= 0:
            errors.append("purchase_price: must be greater than zero")
        purchased = values.get("purchase_date")
        if purchased and purchased > timezone.localdate():
            errors.append("purchase_date: cannot be in the future")
        name = values.get("name")
        if name and purchased:
            key = duplicate_key(name, purchased, values.get("location"))
            if key in self.seen:
                errors.append("duplicate: same name, purchase date and location in this file")
            else:
                for item in Equipment.objects.for_team(team):
                    if duplicate_key(item.name, item.purchase_date, item.location) == key:
                        errors.append(
                            "duplicate: same name, date and location already on the register"
                        )
                        break
                if not errors:
                    self.seen.add(key)
        return errors


def equipment_import_spec() -> ImportSpec:
    return ImportSpec(
        columns=[
            Column(
                "name",
                aliases=["Description", "Item", "Equipment", "Asset name"],
                parser=parse_text,
                required=True,
            ),
            Column(
                "category",
                aliases=["Type", "Kind"],
                parser=parse_choice(Equipment.CATEGORY_CHOICES),
                required=True,
            ),
            Column("location", aliases=["Site", "Place"], parser=parse_text, required=False),
            Column(
                "purchase_date",
                aliases=["Date Purchased", "Purchase Date", "Date", "Purchased"],
                parser=parse_au_date,
                required=True,
            ),
            Column(
                "purchase_price",
                aliases=["Price", "Cost", "Purchase Price", "Amount"],
                parser=parse_money,
                required=True,
            ),
            Column(
                "status",
                aliases=["State", "Condition"],
                parser=_blank_to_in_use,
                required=False,
            ),
        ],
        row_validator=RowChecker(),
    )
