"""Private helpers for apps.files.importing: read an .xlsx and find its header row."""

import io
import logging
import re

from openpyxl import load_workbook

logger = logging.getLogger(__name__)

MAX_BYTES = 5 * 1024 * 1024
HEADER_SCAN_ROWS = 10
NOT_XLSX = "This doesn't look like an Excel .xlsx file."


class ImportFileError(Exception):
    """The file can't be imported at all (unreadable, too big, no header row)."""


def normalise(value) -> str:
    """Lower-case and keep only letters and digits: "Cost (inc GST)" -> "costincgst"."""
    return re.sub(r"[^a-z0-9]", "", str(value).lower()) if value is not None else ""


def is_blank(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def read_bytes(file) -> bytes:
    """Bytes of an UploadedFile, file-like object or bytes, refusing anything over 5 MB."""
    if isinstance(file, (bytes, bytearray)):
        data = bytes(file)
    else:
        data = file.read(MAX_BYTES + 1)
        if not isinstance(data, bytes):
            raise ImportFileError(NOT_XLSX)
    if len(data) > MAX_BYTES:
        raise ImportFileError("The file is larger than 5 MB.")
    return data


def read_rows(data: bytes) -> list[tuple]:
    """Every row of the first (active) sheet as a tuple of cell values. Other sheets are ignored."""
    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        try:
            sheet = workbook.active
            rows = [tuple(row) for row in sheet.iter_rows(values_only=True)] if sheet else []
        finally:
            workbook.close()
    except Exception:
        # Bad zips, missing parts, InvalidFileException, etc: all mean "not a usable .xlsx".
        logger.info("Could not read upload as xlsx", exc_info=True)
        raise ImportFileError(NOT_XLSX) from None
    if not any(not is_blank(cell) for row in rows for cell in row):
        raise ImportFileError("The spreadsheet is empty.")
    return rows


def find_header(rows, columns):
    """Return (row index, {column index: spec Column}, unmatched header texts).

    The header is the first of the first 10 rows where at least half (rounded up) of the
    spec's columns match a header. Raises ImportFileError if there is none."""
    wanted = {
        id(col): {normalise(col.field), *(normalise(a) for a in col.aliases)} - {""}
        for col in columns
    }
    needed = -(-len(columns) // 2)
    for index, row in enumerate(rows[:HEADER_SCAN_ROWS]):
        mapping: dict[int, object] = {}
        used: set[int] = set()
        for position, cell in enumerate(row):
            key = normalise(cell)
            for col in columns:
                if id(col) not in used and key and key in wanted[id(col)]:
                    mapping[position] = col
                    used.add(id(col))
                    break
        if len(used) >= needed:
            missing = [c.field for c in columns if c.required and id(c) not in used]
            if missing:
                raise ImportFileError(
                    f"The header row (row {index + 1}) is missing a required column: "
                    + ", ".join(missing)
                    + "."
                )
            unmatched = [
                str(cell).strip()
                for position, cell in enumerate(row)
                if position not in mapping and not is_blank(cell)
            ]
            return index, mapping, unmatched
    expected = ", ".join(col.aliases[0] if col.aliases else col.field for col in columns)
    raise ImportFileError(f"Couldn't find a header row. Expected columns like: {expected}")
