from datetime import date
from decimal import Decimal

import pytest
from django.template.loader import render_to_string
from django.test import RequestFactory
from django.urls import path

from apps.tables import Column, Filter, TableSpec
from apps.teams.models import Team
from tests.testapp.models import Widget

urlpatterns = [path("widgets/<int:pk>/", lambda request, pk: None, name="widget_detail")]


@pytest.fixture
def team(db):
    return Team.objects.create(name="A Co", slug="a-co")


def make(team, name, colour="red", price=None, bought=None):
    return Widget.objects.create(team=team, name=name, colour=colour, price=price, bought=bought)


SPEC = TableSpec(
    model=Widget,
    columns=[
        Column("name", "Name", link=True),
        Column("colour", "Colour"),
        Column("price", "Price", format="aud"),
        Column("bought", "Bought", format="date"),
    ],
    search_fields=["name", "colour"],
    filters=[Filter("colour", "Colour", [("red", "Red"), ("green", "Green"), ("blue", "Blue")])],
    default_sort="-id",
)


def build(team, query="", spec=SPEC):
    request = RequestFactory().get("/widgets/" + query)
    return spec.build(request, Widget.objects.filter(team=team))


def names(result):
    return [obj.name for obj in result.page.object_list]


def test_search_icontains_across_fields(team):
    make(team, "Hammer", "red")
    make(team, "Spanner", "blue")
    make(team, "Saw", "green")
    assert names(build(team, "?q=HAMM")) == ["Hammer"]
    assert names(build(team, "?q=blue")) == ["Spanner"]


def test_sort_asc_desc(team):
    for n in ["b", "c", "a"]:
        make(team, n)
    assert names(build(team, "?sort=name")) == ["a", "b", "c"]
    assert names(build(team, "?sort=-name")) == ["c", "b", "a"]


def test_unknown_sort_ignored(team):
    for n in ["b", "c", "a"]:
        make(team, n)
    result = build(team, "?sort=password")
    assert names(result) == ["a", "c", "b"]  # default -id
    assert result.sort == "-id"


def test_filter_by_choice(team):
    make(team, "Hammer", "red")
    make(team, "Spanner", "blue")
    result = build(team, "?colour=blue")
    assert names(result) == ["Spanner"]
    assert result.filters[0]["value"] == "blue"


def test_unknown_filter_value_ignored(team):
    make(team, "Hammer", "red")
    make(team, "Spanner", "blue")
    result = build(team, "?colour=purple")
    assert len(names(result)) == 2
    assert result.filters[0]["value"] == ""


def test_paging_25_and_out_of_range_page_gives_last_page(team):
    for i in range(30):
        make(team, f"w{i:02d}")
    assert len(names(build(team))) == 25
    last = build(team, "?page=99")
    assert last.page.number == 2
    assert len(names(last)) == 5
    assert build(team, "?page=junk").page.number == 1


def test_sort_is_deterministic_with_ties(team):
    for _ in range(30):
        make(team, "same")
    p1 = [o.pk for o in build(team, "?sort=name").page.object_list]
    p2 = [o.pk for o in build(team, "?sort=name&page=2").page.object_list]
    assert not set(p1) & set(p2)


def test_querystring_keeps_other_params(team):
    result = build(team, "?q=ham&colour=red&sort=name&page=2&junk=1")
    qs = result.querystring(page=3)
    assert qs.startswith("?")
    assert "q=ham" in qs and "colour=red" in qs and "sort=name" in qs and "page=3" in qs
    assert "junk" not in qs
    cleared = result.querystring(page=None, colour="")
    assert "page" not in cleared and "colour" not in cleared and "q=ham" in cleared


def test_rows_format_cells(team):
    make(team, "Hammer", "red", Decimal("1234.5"), date(2026, 3, 7))
    make(team, "Plain")
    rows = {obj.name: cells for obj, cells in build(team, "?sort=name").rows}
    assert [c["text"] for c in rows["Hammer"]] == ["Hammer", "Red", "$1,234.50", "07/03/2026"]
    assert rows["Hammer"][0]["link"] is True
    assert [c["text"] for c in rows["Plain"]][2:] == ["—", "—"]


def test_headers_toggle_sort(team):
    result = build(team, "?sort=name")
    name_header = result.headers[0]
    assert name_header["arrow"] == "▲"
    assert "sort=-name" in name_header["url"]
    assert "sort=name" in result.headers[1]["url"] or "sort=colour" in result.headers[1]["url"]


def test_template_renders_empty_state(team):
    html = render_to_string("tables/data_table.html", {"table": build(team)})
    assert "No results" in html


def test_template_renders_row_link(team, settings):
    settings.ROOT_URLCONF = __name__
    w = make(team, "Hammer")
    html = render_to_string(
        "tables/data_table.html", {"table": build(team), "row_url_name": "widget_detail"}
    )
    assert f'href="/widgets/{w.pk}/"' in html
    assert "Showing 1–1 of 1" in html


@pytest.mark.parametrize("query", ["?sort=--name", "?sort=---name", "?sort=-", "?sort="])
def test_malformed_sort_ignored(team, query):
    make(team, "a")
    result = build(team, query)
    assert result.sort == "-id"
    assert names(result) == ["a"]


def test_choice_column_renders_label(team):
    make(team, "Hammer", "green")
    spec = TableSpec(Widget, [Column("colour", "Colour")], [], default_sort="-id")
    (_, cells), = build(team, spec=spec).rows
    assert cells[0]["text"] == "Green"


def test_filter_with_int_keys(team):
    first = make(team, "One")
    make(team, "Two")
    spec = TableSpec(
        model=Widget,
        columns=[Column("name", "Name")],
        search_fields=["name"],
        filters=[Filter("id", "Id", [(first.pk, "First"), (first.pk + 1, "Second")])],
        default_sort="id",
    )
    result = build(team, f"?id={first.pk}", spec)
    assert names(result) == ["One"]
    assert result.filters[0]["value"] == str(first.pk)
    html = render_to_string("tables/data_table.html", {"table": result, "row_url_name": ""})
    assert f'value="{first.pk}" selected' in html


def test_aware_datetime_renders_in_local_time():
    from datetime import UTC, datetime

    from apps.tables.spec import _format

    # 15:00 UTC on 30 June is 01:00 on 1 July in Sydney (UTC+10).
    value = datetime(2026, 6, 30, 15, 0, tzinfo=UTC)
    assert _format(value, "date") == "01/07/2026"
