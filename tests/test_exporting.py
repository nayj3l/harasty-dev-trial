import csv
import io
from datetime import date
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from apps.files.exporting import export_csv, export_xlsx
from apps.teams.models import Team
from tests.testapp.models import Widget

COLUMNS = [
    ("name", "Name"),
    ("colour", "Colour"),
    ("price", "Price"),
    ("bought", "Bought"),
]


@pytest.fixture
def widgets(db):
    team = Team.objects.create(name="T")
    Widget.objects.create(
        team=team, name="Bolt", colour="green", price=Decimal("1234.50"), bought=date(2026, 3, 7)
    )
    Widget.objects.create(team=team, name="Nut", colour="red")
    return Widget.objects.order_by("name")


def sheet(response):
    return load_workbook(io.BytesIO(response.content)).active


def csv_rows(response):
    text = response.content.decode("utf-8-sig")
    return list(csv.reader(io.StringIO(text)))


def test_xlsx_headers_and_values(widgets):
    ws = sheet(export_xlsx(widgets, COLUMNS, "widgets"))
    assert [c.value for c in ws[1]] == ["Name", "Colour", "Price", "Bought"]
    assert ws["A1"].font.bold
    assert ws["C2"].value == 1234.5
    assert ws["C2"].number_format == "#,##0.00"
    assert ws["D2"].value.date() == date(2026, 3, 7)
    assert ws["D2"].number_format == "DD/MM/YYYY"
    assert ws["B2"].value == "Green"
    assert ws["C3"].value is None
    assert ws.title == "widgets"


def test_csv_bom_and_au_date(widgets):
    response = export_csv(widgets, COLUMNS, "widgets")
    assert response.content.startswith(b"\xef\xbb\xbf")
    rows = csv_rows(response)
    assert rows[0] == ["Name", "Colour", "Price", "Bought"]
    assert rows[1] == ["Bolt", "Green", "1234.50", "07/03/2026"]
    assert rows[2] == ["Nut", "Red", "", ""]


def test_attachment_filename(widgets):
    r1 = export_xlsx(widgets, COLUMNS, "suppliers")
    assert r1["Content-Disposition"] == 'attachment; filename="suppliers.xlsx"'
    r2 = export_xlsx(widgets, COLUMNS, "suppliers.xlsx")
    assert r2["Content-Disposition"] == 'attachment; filename="suppliers.xlsx"'
    r3 = export_csv(widgets, COLUMNS, "suppliers")
    assert r3["Content-Disposition"] == 'attachment; filename="suppliers.csv"'
    assert r3["Content-Type"].startswith("text/csv")
    assert "spreadsheetml" in r1["Content-Type"]


def test_csv_formula_injection(db):
    team = Team.objects.create(name="T")
    for name in ["=1+1", "+x", "-x", "@x", "fine"]:
        Widget.objects.create(team=team, name=name)
    rows = csv_rows(export_csv(Widget.objects.order_by("id"), [("name", "Name")], "w"))
    assert [r[0] for r in rows[1:]] == ["'=1+1", "'+x", "'-x", "'@x", "fine"]


def test_xlsx_formula_injection(db):
    team = Team.objects.create(name="T")
    Widget.objects.create(team=team, name="=1+1")
    ws = sheet(export_xlsx(Widget.objects.all(), [("name", "Name")], "w"))
    assert ws["A2"].data_type == "s"
    assert ws["A2"].value == "=1+1"


def test_dotted_attr_with_none(widgets):
    w = widgets.get(name="Bolt")
    w.team.name = "Acme"
    cols = [("name", "Name"), ("team.name", "Team"), ("missing.thing", "X")]
    rows = csv_rows(export_csv([w], cols, "w"))
    assert rows[1] == ["Bolt", "Acme", ""]


def test_filename_sheet_title_sanitised(widgets):
    ws = sheet(export_xlsx(widgets, COLUMNS, "a[b]:c*" + "x" * 40))
    assert len(ws.title) <= 31
    assert not set(ws.title) & set("[]:*?/\\")


def test_csv_negative_numbers_have_no_apostrophe():
    class Row:
        def __init__(self, v):
            self.v = v

    rows = [Row(v) for v in [-5, -2.5, "-12.00", "-$12.00", "+1,200.50", "-x", "=SUM(A1)"]]
    out = csv_rows(export_csv(rows, [("v", "V")], "w"))
    assert [r[0] for r in out[1:]] == [
        "-5", "-2.5", "-12.00", "-$12.00", "+1,200.50", "'-x", "'=SUM(A1)",
    ]


def test_xlsx_illegal_control_characters_are_stripped(db):
    team = Team.objects.create(name="T")
    Widget.objects.create(team=team, name="bad\x0bname")
    ws = sheet(export_xlsx(Widget.objects.all(), [("name", "Na\x0bme")], "w"))
    assert ws["A1"].value == "Name"
    assert ws["A2"].value == "badname"


def test_filename_header_is_sanitised(widgets):
    r = export_csv(widgets, COLUMNS, 'a"b\r\nc')
    assert r["Content-Disposition"] == 'attachment; filename="abc.csv"'
    r = export_csv(widgets, COLUMNS, "Café report")
    assert r["Content-Disposition"] == (
        "attachment; filename=\"Cafe report.csv\"; "
        "filename*=UTF-8''Caf%C3%A9%20report.csv"
    )
