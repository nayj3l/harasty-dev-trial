import io
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.http import Http404
from django.test import RequestFactory
from django.utils import timezone
from openpyxl import Workbook

from apps.audit.models import AuditEntry
from apps.files.importing import (
    Column,
    ImportAlreadyUndone,
    ImportFileError,
    ImportSpec,
    confirm,
    load_preview,
    preview,
    undo,
)
from apps.files.models import ImportBatch, ImportBatchItem, PendingImport
from apps.files.parsers import ParseError, parse_au_date, parse_choice, parse_money
from apps.teams.models import Team
from tests.testapp.models import Widget

User = get_user_model()
FIXTURE = Path(__file__).parent / "fixtures" / "messy_widgets.xlsx"


def widget_spec(**kwargs):
    return ImportSpec(
        columns=[
            Column("name", aliases=["Item"], required=True),
            Column("colour", aliases=["Colour", "Color"], parser=parse_choice(Widget.COLOURS)),
            Column("price", aliases=["Cost (inc GST)", "Price"], parser=parse_money),
            Column("bought", aliases=["Bought", "Date"], parser=parse_au_date),
        ],
        **kwargs,
    )


def make_request(team, user):
    req = RequestFactory().post("/")
    req.team = team
    req.user = user
    return req


@pytest.fixture
def team():
    return Team.objects.create(name="Demo Co", slug="demo-co")


@pytest.fixture
def user():
    return User.objects.create_user(username="a@demo.test", email="a@demo.test", password="x")


@pytest.fixture
def request_(team, user):
    return make_request(team, user)


def xlsx_bytes(rows):
    wb = Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def messy():
    return FIXTURE.read_bytes()


def create_widget(request):
    return lambda values: Widget.objects.create(team=request.team, **values)


@pytest.mark.django_db
def test_header_row_found_below_title(request_):
    result = preview(io.BytesIO(messy()), widget_spec(), request_)
    assert result.header_row == 3
    assert result.unmatched_headers == []


@pytest.mark.django_db
def test_aliases_case_and_space_insensitive(request_):
    data = xlsx_bytes([[" ITEM ", "color", "price", "DATE"], ["Cog", "red", "5", "1/2/2025"]])
    result = preview(data, widget_spec(), request_)
    assert result.header_row == 1
    assert result.rows[0].values == {
        "name": "Cog", "colour": "red", "price": Decimal("5.00"), "bought": date(2025, 2, 1),
    }


@pytest.mark.django_db
def test_extra_headers_are_listed(request_):
    data = xlsx_bytes([["Item", "Colour", "Notes"], ["Cog", "red", "x"]])
    result = preview(data, widget_spec(), request_)
    assert result.unmatched_headers == ["Notes"]


@pytest.mark.django_db
def test_good_and_error_rows_counted(request_):
    result = preview(messy(), widget_spec(), request_)
    assert len(result.good_rows) == 6
    assert len(result.error_rows) == 3
    assert result.errors == result.error_rows
    assert [r.row_number for r in result.error_rows] == [11, 12, 13]
    assert result.error_rows[0].errors == ["name: is required"]
    assert result.error_rows[1].errors[0].startswith("bought: ")
    assert result.error_rows[2].errors[0].startswith("price: ")
    assert result.good_rows[0].values["colour"] == "green"
    assert result.good_rows[0].values["price"] == Decimal("1234.50")


@pytest.mark.django_db
def test_blank_optional_cell_gives_none_without_calling_parser(request_):
    data = xlsx_bytes([["Item", "Price"], ["Cog", None]])
    result = preview(data, widget_spec(), request_)
    assert result.rows[0].values["price"] is None
    assert result.rows[0].errors == []


@pytest.mark.django_db
def test_row_validator_errors_added(request_):
    def validator(values, team):
        return ["Name is taken"] if values["name"] == "Sprocket" else []

    result = preview(messy(), widget_spec(row_validator=validator), request_)
    assert len(result.good_rows) == 5
    bad = [r for r in result.rows if "Name is taken" in r.errors]
    assert len(bad) == 1


@pytest.mark.django_db
def test_unexpected_parser_exception_becomes_row_error(request_):
    def boom(value):
        raise RuntimeError("secret detail")

    spec = ImportSpec(columns=[Column("name", aliases=["Item"], parser=boom)])
    result = preview(xlsx_bytes([["Item"], ["x"]]), spec, request_)
    assert result.rows[0].errors == ["name: couldn't read this value"]


@pytest.mark.django_db
def test_parse_error_message_names_field(request_):
    def bad(value):
        raise ParseError("is odd")

    spec = ImportSpec(columns=[Column("name", aliases=["Item"], parser=bad)])
    result = preview(xlsx_bytes([["Item"], ["x"]]), spec, request_)
    assert result.rows[0].errors == ["name: is odd"]


@pytest.mark.django_db
def test_no_header_raises_ImportFileError(request_):
    data = xlsx_bytes([["foo", "bar"], [1, 2]])
    with pytest.raises(ImportFileError, match="Couldn't find a header row.*Item, Colour"):
        preview(data, widget_spec(), request_)


@pytest.mark.django_db
def test_missing_required_column_named(request_):
    data = xlsx_bytes([["Colour", "Price"], ["red", "1"]])
    with pytest.raises(ImportFileError, match="name"):
        preview(data, widget_spec(), request_)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "data",
    [b"Item,Colour\nCog,red\n", b"", b"\x89PNG\r\n\x1a\n" + b"0" * 50, xlsx_bytes([])],
)
def test_csv_or_garbage_bytes_raise_ImportFileError(request_, data):
    with pytest.raises(ImportFileError):
        preview(data, widget_spec(), request_)


@pytest.mark.django_db
def test_file_over_5mb_rejected(request_):
    with pytest.raises(ImportFileError, match="larger than 5 MB"):
        preview(b"0" * (5 * 1024 * 1024 + 1), widget_spec(), request_)


@pytest.mark.django_db
def test_accepts_uploaded_file(request_):
    from django.core.files.uploadedfile import SimpleUploadedFile

    upload = SimpleUploadedFile("anything.txt", messy())
    assert len(preview(upload, widget_spec(), request_).good_rows) == 6


@pytest.mark.django_db
def test_pending_rows_round_trip_types(request_):
    result = preview(messy(), widget_spec(), request_)
    loaded = load_preview(result.token, request_)
    assert loaded.header_row == 3
    assert loaded.rows == result.rows
    first = loaded.good_rows[0].values
    assert first["price"] == Decimal("1234.50")
    assert isinstance(first["price"], Decimal)
    assert isinstance(first["bought"], date)


@pytest.mark.django_db
def test_preview_deletes_old_pending_imports_for_same_team_only(request_, team, user):
    other = Team.objects.create(name="Other", slug="other")
    old_mine = preview(messy(), widget_spec(), request_)
    old_theirs = preview(messy(), widget_spec(), make_request(other, user))
    PendingImport.objects.update(created_at=timezone.now() - timedelta(hours=25))
    preview(messy(), widget_spec(), request_)
    assert not PendingImport.objects.filter(token=old_mine.token).exists()
    assert PendingImport.objects.filter(token=old_theirs.token).exists()


@pytest.mark.django_db
def test_load_preview_other_team_404(request_, user):
    result = preview(messy(), widget_spec(), request_)
    other = Team.objects.create(name="Other", slug="other")
    with pytest.raises(Http404):
        load_preview(result.token, make_request(other, user))
    with pytest.raises(Http404):
        load_preview("nope", request_)


@pytest.mark.django_db
def test_confirm_creates_only_good_rows_and_audits(request_, team):
    result = preview(messy(), widget_spec(), request_)
    batch = confirm(result, request_, create_fn=create_widget(request_))
    assert Widget.objects.for_team(team).count() == 6
    assert batch.row_count == 6
    assert batch.team == team
    assert ImportBatchItem.objects.filter(batch=batch).count() == 6
    entry = AuditEntry.objects.get(action="imported")
    assert entry.changes == {"rows": "6"}
    assert not PendingImport.objects.filter(token=result.token).exists()
    assert ImportBatch.objects.for_team(team).get() == batch


@pytest.mark.django_db
def test_confirm_twice_second_load_404s(request_):
    result = preview(messy(), widget_spec(), request_)
    confirm(result, request_, create_fn=create_widget(request_))
    with pytest.raises(Http404):
        load_preview(result.token, request_)


@pytest.mark.django_db
def test_confirm_with_no_good_rows_raises(request_):
    data = xlsx_bytes([["Item", "Price"], [None, "5"]])
    result = preview(data, widget_spec(), request_)
    with pytest.raises(ImportFileError, match="no rows to import"):
        confirm(result, request_, create_fn=create_widget(request_))


@pytest.mark.django_db
def test_confirm_is_atomic(request_, team):
    result = preview(messy(), widget_spec(), request_)
    calls = []

    def flaky(values):
        calls.append(1)
        if len(calls) == 3:
            raise RuntimeError("db down")
        return Widget.objects.create(team=team, **values)

    with pytest.raises(RuntimeError):
        confirm(result, request_, create_fn=flaky)
    assert Widget.objects.count() == 0
    assert ImportBatch.objects.count() == 0
    assert PendingImport.objects.filter(token=result.token).exists()


@pytest.mark.django_db
def test_undo_deletes_batch_objects_and_audits(request_, team):
    batch = confirm(
        preview(messy(), widget_spec(), request_), request_, create_fn=create_widget(request_)
    )
    Widget.objects.create(team=team, name="Keep me")
    assert undo(batch, request_) == 6
    assert list(Widget.objects.values_list("name", flat=True)) == ["Keep me"]
    batch.refresh_from_db()
    assert batch.undone_at is not None
    assert AuditEntry.objects.get(action="import_undone").changes == {"rows": "6"}


@pytest.mark.django_db
def test_undo_twice_raises(request_):
    batch = confirm(
        preview(messy(), widget_spec(), request_), request_, create_fn=create_widget(request_)
    )
    undo(batch, request_)
    with pytest.raises(ImportAlreadyUndone):
        undo(batch, request_)


@pytest.mark.django_db
def test_undo_skips_already_deleted_object(request_):
    batch = confirm(
        preview(messy(), widget_spec(), request_), request_, create_fn=create_widget(request_)
    )
    Widget.objects.order_by("pk").first().delete()
    assert undo(batch, request_) == 5
    assert Widget.objects.count() == 0


@pytest.mark.django_db
def test_undo_other_team_batch_404s_and_changes_nothing(request_, user):
    batch = confirm(
        preview(messy(), widget_spec(), request_), request_, create_fn=create_widget(request_)
    )
    other = Team.objects.create(name="Other", slug="other")
    with pytest.raises(Http404):
        undo(batch, make_request(other, user))
    assert Widget.objects.count() == 6
    batch.refresh_from_db()
    assert batch.undone_at is None
    assert not AuditEntry.objects.filter(action="import_undone").exists()


@pytest.mark.django_db
def test_confirm_same_preview_twice_does_not_duplicate(request_):
    result = preview(messy(), widget_spec(), request_)
    confirm(result, request_, create_fn=create_widget(request_))
    with pytest.raises(ImportFileError, match="already confirmed or has expired"):
        confirm(result, request_, create_fn=create_widget(request_))
    assert Widget.objects.count() == 6
    assert ImportBatch.objects.count() == 1


@pytest.mark.django_db
def test_confirm_no_good_rows_keeps_pending_import(request_):
    result = preview(xlsx_bytes([["Item", "Price"], [None, "5"]]), widget_spec(), request_)
    with pytest.raises(ImportFileError):
        confirm(result, request_, create_fn=create_widget(request_))
    assert PendingImport.objects.filter(token=result.token).exists()


@pytest.mark.django_db
def test_datetime_values_round_trip(request_):
    import datetime as dt

    stamp = dt.datetime(2025, 3, 4, 5, 6)
    spec = ImportSpec(columns=[Column("name", aliases=["Item"], parser=lambda v: stamp)])
    result = preview(xlsx_bytes([["Item"], ["x"]]), spec, request_)
    loaded = load_preview(result.token, request_)
    assert loaded.rows[0].values["name"] == stamp
    assert isinstance(loaded.rows[0].values["name"], dt.datetime)


@pytest.mark.django_db
def test_parser_returning_unsupported_type_names_column(request_):
    spec = ImportSpec(columns=[Column("name", aliases=["Item"], parser=lambda v: object())])
    with pytest.raises(TypeError, match="Parser for 'name' returned a object"):
        preview(xlsx_bytes([["Item"], ["x"]]), spec, request_)


@pytest.mark.django_db
def test_create_fn_must_return_saved_object(request_):
    result = preview(messy(), widget_spec(), request_)
    with pytest.raises(ValueError, match="create_fn must return a saved object"):
        confirm(result, request_, create_fn=lambda v: Widget(team=request_.team, **v))
    assert ImportBatch.objects.count() == 0
    assert PendingImport.objects.filter(token=result.token).exists()


@pytest.mark.django_db
def test_row_cap(request_):
    rows = [["Item", "Colour"]] + [["w", "red"]] * 5001
    with pytest.raises(ImportFileError, match="more than 5,000 rows"):
        preview(xlsx_bytes(rows), widget_spec(), request_)
    ok = [["Item", "Colour"]] + [["w", "red"]] * 5000
    assert len(preview(xlsx_bytes(ok), widget_spec(), request_).rows) == 5000


@pytest.mark.django_db
def test_undo_deletes_records_edited_after_import(request_):
    batch = confirm(
        preview(messy(), widget_spec(), request_), request_, create_fn=create_widget(request_)
    )
    Widget.objects.update(name="Edited")
    assert undo(batch, request_) == 6
    assert Widget.objects.count() == 0


@pytest.mark.django_db
def test_row_validator_can_read_column_missing_from_file(request_):
    seen = []

    def validator(values, team):
        seen.append(values["price"])
        return []

    data = xlsx_bytes([["Item", "Colour"], ["Cog", "red"]])
    result = preview(data, widget_spec(row_validator=validator), request_)
    assert seen == [None]
    assert result.rows[0].errors == []


@pytest.mark.django_db
def test_row_validator_crash_becomes_row_error(request_, caplog):
    def validator(values, team):
        raise RuntimeError("boom")

    data = xlsx_bytes([["Item", "Colour"], ["Cog", "red"]])
    result = preview(data, widget_spec(row_validator=validator), request_)
    assert result.rows[0].errors == ["couldn't check this row"]
    assert "row_validator failed" in caplog.text
