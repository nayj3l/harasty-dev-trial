"""Excel import in three steps: preview(), confirm(), undo().

Only .xlsx is accepted, and only the first (active) sheet is read. Reading and header
detection live in apps.files._xlsx. A caller builds an ImportSpec, shows the preview to the
user, then calls confirm() with a create_fn that saves one row, e.g.
`lambda values: Widget.objects.create(team=request.team, **values)`.

Parsers must return text, numbers, Decimal, date, datetime or None: parsed rows are stored
as JSON between preview and confirm, so anything else raises a TypeError naming the column.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.contrib.contenttypes.models import ContentType
from django.db import models, transaction
from django.http import Http404
from django.utils import timezone

from apps.audit.log import record
from apps.files._xlsx import ImportFileError, find_header, is_blank, read_bytes, read_rows
from apps.files.models import ImportBatch, ImportBatchItem, PendingImport
from apps.files.parsers import ParseError, parse_text
from apps.teams.models import Team

__all__ = [
    "Column", "ImportAlreadyUndone", "ImportFileError", "ImportPreview", "ImportSpec",
    "RowResult", "confirm", "load_preview", "preview", "undo",
]

logger = logging.getLogger(__name__)

PENDING_LIFETIME = timedelta(hours=24)
MAX_DATA_ROWS = 5000


class ImportAlreadyUndone(Exception):
    """The batch was undone before."""


@dataclass
class Column:
    field: str
    aliases: list[str] = field(default_factory=list)
    parser: Callable = parse_text
    required: bool = False


@dataclass
class ImportSpec:
    columns: list[Column]
    # Called once per row, in file order, with (parsed values, team) for rows that parsed
    # cleanly; returns problem messages.
    row_validator: Callable[[dict, Team], list[str]] | None = None


@dataclass
class RowResult:
    row_number: int  # the Excel row number, 1-based
    values: dict
    errors: list[str]


@dataclass
class ImportPreview:
    token: str
    header_row: int
    rows: list[RowResult]
    unmatched_headers: list[str]

    @property
    def good_rows(self) -> list[RowResult]:
        return [r for r in self.rows if not r.errors]

    @property
    def error_rows(self) -> list[RowResult]:
        return [r for r in self.rows if r.errors]

    @property
    def errors(self) -> list[RowResult]:
        # The contract's name for error_rows.
        return self.error_rows


def _parse_row(spec: ImportSpec, mapping: dict, row: tuple):
    values, errors = {c.field: None for c in spec.columns}, []
    for position, col in mapping.items():
        cell = row[position] if position < len(row) else None
        if is_blank(cell):
            if col.required:
                errors.append(f"{col.field}: is required")
            values[col.field] = None
            continue
        try:
            values[col.field] = col.parser(cell)
        except ParseError as exc:
            errors.append(f"{col.field}: {exc}")
            values[col.field] = None
        except Exception:
            logger.exception("Import parser for %s failed", col.field)
            errors.append(f"{col.field}: couldn't read this value")
            values[col.field] = None
    return values, errors


def _encode(value, column: str):
    if isinstance(value, Decimal):
        return {"$decimal": str(value)}
    if isinstance(value, datetime):  # before date: datetime is a subclass of date
        return {"$datetime": value.isoformat()}
    if isinstance(value, date):
        return {"$date": value.isoformat()}
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(
        f"Parser for {column!r} returned a {type(value).__name__}; parsers must return "
        "text, numbers, Decimal, date, datetime or None."
    )


def _decode(value):
    if isinstance(value, dict):
        if "$decimal" in value:
            return Decimal(value["$decimal"])
        if "$datetime" in value:
            return datetime.fromisoformat(value["$datetime"])
        if "$date" in value:
            return date.fromisoformat(value["$date"])
    return value


def _to_json(rows: list[RowResult]) -> list[dict]:
    return [
        {
            "row_number": r.row_number,
            "values": {k: _encode(v, k) for k, v in r.values.items()},
            "errors": r.errors,
        }
        for r in rows
    ]


def _from_json(data: list[dict]) -> list[RowResult]:
    return [
        RowResult(d["row_number"], {k: _decode(v) for k, v in d["values"].items()}, d["errors"])
        for d in data
    ]


def preview(file, spec: ImportSpec, request) -> ImportPreview:
    """Read, parse and validate an upload, and save it as a PendingImport for confirm()."""
    rows = read_rows(read_bytes(file))
    header_index, mapping, unmatched = find_header(rows, spec.columns)
    if len(rows) - header_index - 1 > MAX_DATA_ROWS:
        raise ImportFileError("The file has more than 5,000 rows.")
    results: list[RowResult] = []
    for index in range(header_index + 1, len(rows)):
        row = rows[index]
        if all(is_blank(row[p]) for p in mapping if p < len(row)):
            continue
        values, errors = _parse_row(spec, mapping, row)
        if not errors and spec.row_validator:
            try:
                errors.extend(spec.row_validator(values, request.team))
            except Exception:
                logger.exception("Import row_validator failed")
                errors.append("couldn't check this row")
        results.append(RowResult(index + 1, values, errors))
    PendingImport.objects.filter(
        team=request.team, created_at__lt=timezone.now() - PENDING_LIFETIME
    ).delete()
    user = getattr(request, "user", None)
    pending = PendingImport.objects.create(
        team=request.team,
        user=user if user is not None and user.is_authenticated else None,
        rows=_to_json(results),
        header_row=header_index + 1,
        unmatched_headers=unmatched,
    )
    return ImportPreview(pending.token, header_index + 1, results, unmatched)


def load_preview(token: str, request) -> ImportPreview:
    """The saved preview for this team, or Http404."""
    try:
        pending = PendingImport.objects.get(token=token, team=request.team)
    except PendingImport.DoesNotExist:
        raise Http404("That import has expired or was already confirmed.") from None
    return ImportPreview(
        pending.token, pending.header_row, _from_json(pending.rows), pending.unmatched_headers
    )


def confirm(preview: ImportPreview, request, create_fn: Callable[[dict], models.Model]):
    """Create the good rows in one transaction. Raises ImportFileError if there are none."""
    good = preview.good_rows
    if not good:
        # Checked before the claim below, so a rejected confirm doesn't consume the preview.
        raise ImportFileError("There are no rows to import.")
    user = getattr(request, "user", None)
    with transaction.atomic():
        # Claim the pending import first: a double-click's second request finds nothing.
        claimed, _ = PendingImport.objects.filter(token=preview.token, team=request.team).delete()
        if not claimed:
            raise ImportFileError("That import was already confirmed or has expired.")
        batch = ImportBatch.objects.create(
            team=request.team,
            user=user if user is not None and user.is_authenticated else None,
        )
        for row in good:
            obj = create_fn(row.values)
            if obj is None or obj.pk is None:
                raise ValueError("create_fn must return a saved object.")
            ImportBatchItem.objects.create(
                batch=batch,
                content_type=ContentType.objects.get_for_model(type(obj)),
                object_id=str(obj.pk),
            )
        batch.row_count = len(good)
        batch.save(update_fields=["row_count"])
        record(request, "imported", batch, {"rows": len(good)})
    return batch


def undo(batch: ImportBatch, request) -> int:
    """Delete what the batch created and return how many objects were deleted.

    Objects already deleted are skipped. Objects edited since the import are still deleted.
    A PROTECT foreign key pointing at an imported record makes the delete raise
    ProtectedError (the whole undo rolls back); the caller should handle it."""
    if batch.team_id != request.team.pk:
        raise Http404("No such import.")
    with transaction.atomic():
        claimed = ImportBatch.objects.filter(pk=batch.pk, undone_at__isnull=True).update(
            undone_at=timezone.now()
        )
        if not claimed:
            raise ImportAlreadyUndone("This import was already undone.")
        by_type: dict[int, list[str]] = {}
        for item in batch.items.all():
            by_type.setdefault(item.content_type_id, []).append(item.object_id)
        deleted = 0
        for type_id, ids in by_type.items():
            model = ContentType.objects.get_for_id(type_id).model_class()
            if model is None:
                continue
            found = model._default_manager.filter(pk__in=ids)
            deleted += found.count()
            found.delete()
        batch.refresh_from_db()
        record(request, "import_undone", batch, {"rows": deleted})
    return deleted
