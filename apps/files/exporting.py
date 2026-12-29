"""Download a queryset as an Excel (.xlsx) or CSV file.

columns is a list of (field_or_dotted_attr, header). Dotted paths stop quietly at
None, callables are called, and choice fields show their label.
"""

import csv
import io
import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal
from urllib.parse import quote

from django.http import HttpResponse
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

XLSX_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_WIDTH = 50
PLAIN_NUMBER = re.compile(r"^[-+]?\$?\d[\d,]*(\.\d+)?$")
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


def with_extension(filename: str, ext: str) -> str:
    """Return filename with exactly one trailing .ext."""
    name = filename.strip() or "export"
    if name.lower().endswith(f".{ext}"):
        name = name[: -(len(ext) + 1)]
    return f"{name}.{ext}"


def attachment(response, filename: str):
    """Set Content-Disposition; quotes/newlines are dropped, non-ASCII gets filename*."""
    clean = re.sub(r'["\r\n\\]', "", filename)
    ascii_name = unicodedata.normalize("NFKD", clean).encode("ascii", "ignore").decode()
    value = f'attachment; filename="{ascii_name}"'
    if ascii_name != clean:
        value += f"; filename*=UTF-8''{quote(clean)}"
    response["Content-Disposition"] = value
    return response


def resolve(obj, path: str):
    """Value of a field or dotted attribute; choices give their label.

    An unknown attribute (or None anywhere in the chain) gives None, a blank cell.
    """
    if "." not in path:
        display = getattr(obj, f"get_{path}_display", None)
        if display is not None:
            return display()
    value = obj
    for part in path.split("."):
        if value is None:
            return None
        value = getattr(value, part, None)
        if callable(value):
            value = value()
    return value


def _rows(queryset):
    return queryset.iterator() if hasattr(queryset, "iterator") else iter(queryset)


def _local(value: datetime) -> datetime:
    if timezone.is_aware(value):
        value = timezone.localtime(value)
    return value.replace(tzinfo=None)


def _clean(text: str) -> str:
    return ILLEGAL_CHARACTERS_RE.sub("", text)


def _sheet_title(stem: str) -> str:
    return re.sub(r"[\[\]:*?/\\]", "", stem)[:31] or "Export"


def export_xlsx(queryset, columns, filename: str) -> HttpResponse:
    filename = with_extension(filename, "xlsx")
    wb = Workbook()
    ws = wb.active
    ws.title = _sheet_title(filename[: -len(".xlsx")])
    ws.append([_clean(header) for _, header in columns])
    for cell in ws[1]:
        cell.font = Font(bold=True)
    widths = [len(header) for _, header in columns]

    for obj in _rows(queryset):
        cells = []
        for i, (path, _) in enumerate(columns):
            value = resolve(obj, path)
            if isinstance(value, bool):
                value = "Yes" if value else "No"
            elif isinstance(value, datetime):
                value = _local(value)
            elif value is not None and not isinstance(value, (date, int, float, Decimal)):
                value = _clean(str(value))
            cells.append(value)
            shown = "" if value is None else str(value)
            widths[i] = max(widths[i], min(len(shown), MAX_WIDTH))
        ws.append(cells)
        for cell in ws[ws.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = "s"  # never let openpyxl treat "=..." as a formula
            elif isinstance(cell.value, datetime):
                cell.number_format = "DD/MM/YYYY HH:MM"
            elif isinstance(cell.value, date):
                cell.number_format = "DD/MM/YYYY"
            elif isinstance(cell.value, Decimal):
                cell.number_format = "#,##0.00"

    for i, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = min(width, MAX_WIDTH) + 2
    buffer = io.BytesIO()
    wb.save(buffer)
    return attachment(HttpResponse(buffer.getvalue(), content_type=XLSX_TYPE), filename)


def _csv_value(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, datetime):
        return _local(value).strftime("%d/%m/%Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, Decimal):
        return f"{value:.2f}"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    if text.startswith(FORMULA_STARTS) and not PLAIN_NUMBER.match(text):
        text = "'" + text
    return text


def export_csv(queryset, columns, filename: str) -> HttpResponse:
    filename = with_extension(filename, "csv")
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([header for _, header in columns])
    for obj in _rows(queryset):
        writer.writerow([_csv_value(resolve(obj, path)) for path, _ in columns])
    body = "\ufeff" + buffer.getvalue()
    response = HttpResponse(body.encode("utf-8"), content_type="text/csv; charset=utf-8")
    return attachment(response, filename)
