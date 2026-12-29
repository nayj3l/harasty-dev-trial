"""Build tests/fixtures/messy_widgets.xlsx, a deliberately untidy stocktake sheet.

Run with: uv run python tests/fixtures/make_messy.py
"""

from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook

ROWS = [
    ["Widget stocktake"],
    [],
    ["Item", "Colour", "Cost (inc GST)", "Bought"],
    ["Sprocket", " GREEN ", "$1,234.50", date(2025, 11, 5)],
    ["Cog", "Red", 99, "31/12/2025"],
    ["Gear", "blue", "1,000", "3 Mar 2025"],
    ["Lever", "RED", 12.5, date(2025, 1, 2)],
    ["Pulley", "Green", "$0.99", "01/02/2025"],
    ["Spring", "Blue", "45", "2025-04-30"],
    [],
    [None, "Red", "10", "01/01/2025"],
    ["Bad date", "Red", "10", "32/13/2025"],
    ["Bad price", "Red", "abc", "01/01/2025"],
]


def build(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Stock"
    for row in ROWS:
        ws.append(row)
    wb.properties.creator = "starter"
    wb.properties.created = wb.properties.modified = datetime(2025, 1, 1)
    wb.save(path)


if __name__ == "__main__":
    build(Path(__file__).with_name("messy_widgets.xlsx"))
