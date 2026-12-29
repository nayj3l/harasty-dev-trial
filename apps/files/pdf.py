"""Simple A4 PDF reports (title, sections of tables, optional totals) using fpdf2."""

import re
from dataclasses import dataclass

from django.http import HttpResponse
from django.utils import timezone
from fpdf import FPDF

from apps.files.exporting import attachment, with_extension

_REPLACEMENTS = {
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": "-",
    "\u2026": "...",
    "\u00a0": " ",
}
_NUMERIC = re.compile(r"^[-+(]?\$?\s?[\d,]+(\.\d+)?%?\)?$")
MAX_COL_SHARE = 0.6  # no column may take more than this share of the page


COMPRESS = True  # tests switch this off to read text out of the PDF


@dataclass
class Section:
    heading: str
    headers: list[str]
    rows: list[list[str]]
    total_label: str | None = None
    total: str | None = None


def _latin1(text) -> str:
    """Make text safe for the core PDF fonts (Latin-1 only)."""
    text = str(text)
    for old, new in _REPLACEMENTS.items():
        text = text.replace(old, new)
    return "".join(ch if ord(ch) < 256 else "?" for ch in text)


class _Report(FPDF):
    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", size=8)
        self.cell(0, 8, f"Page {self.page_no()} of {{nb}}", align="C")


def _is_number(text: str) -> bool:
    return bool(_NUMERIC.match(text))


def _widths(pdf: _Report, section: Section, usable: float) -> list[float]:
    """Proportional to content, but numeric columns always get room for their widest value."""
    count = len(section.headers)
    if count == 0:
        return []
    if count == 1:
        return [usable]
    pdf.set_font("Helvetica", "", 9)
    sample = [section.headers] + section.rows[:100]
    want = [
        max(min(max(len(_latin1(r[i])) for r in sample if i < len(r)), 40), 6)
        for i in range(count)
    ]
    total = sum(want)
    widths = [min(usable * w / total, usable * MAX_COL_SHARE) for w in want]
    needs = {}
    for i in range(count):
        numbers = [
            pdf.get_string_width(_latin1(r[i])) + 3
            for r in section.rows
            if i < len(r) and _is_number(_latin1(r[i]))
        ]
        if numbers and max(numbers) > widths[i]:
            needs[i] = max(numbers)
    if needs:
        spare = usable - sum(needs.values())
        others = [i for i in range(count) if i not in needs]
        other_total = sum(want[i] for i in others) or 1
        for i, w in needs.items():
            widths[i] = w
        for i in others:
            widths[i] = max(spare, 0) * want[i] / other_total
    return widths


def _row(pdf: _Report, widths, values):
    for width, value in zip(widths, values, strict=False):
        text = _latin1(value)
        number = _is_number(text)
        pdf.set_font("Helvetica", "", 9)
        if not number and pdf.get_string_width(text) > width - 2:
            # truncate rather than wrap, and show that we did
            while text and pdf.get_string_width(text + "...") > width - 2:
                text = text[:-1]
            text = text.rstrip() + "..."
        pdf.cell(width, 6, text, border="B", align="R" if number else "L")
    pdf.ln()


def _header(pdf: _Report, widths, headers):
    pdf.set_fill_color(230, 230, 230)
    pdf.set_font("Helvetica", "B", 9)
    for width, header in zip(widths, headers, strict=False):
        pdf.cell(width, 7, _latin1(header), border="B", fill=True)
    pdf.ln()


def render_pdf(title: str, sections: list[Section], filename: str) -> HttpResponse:
    """Build an A4 report: title, generated date, then each section as a table.

    A Section with no headers and no rows draws only its heading (if any) and its
    bold total line, so a caller can finish the report with a closing total line:

        sections = [Section(g.terms, HEADERS, g.rows, "Total", g.total) for g in groups]
        sections.append(Section("", [], [], "Overall total", "$1,234.50"))
        return render_pdf("Suppliers by payment terms", sections, "suppliers")
    """
    filename = with_extension(filename, "pdf")
    pdf = _Report(orientation="P", unit="mm", format="A4")
    pdf.set_compression(COMPRESS)
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, _latin1(title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=9)
    pdf.cell(
        0, 6, f"Generated {timezone.localdate():%d/%m/%Y}", new_x="LMARGIN", new_y="NEXT"
    )
    pdf.ln(4)
    usable = pdf.w - pdf.l_margin - pdf.r_margin

    for section in sections:
        widths = _widths(pdf, section, usable)
        if pdf.get_y() > pdf.h - 50:
            pdf.add_page()
        if section.heading:
            pdf.set_font("Helvetica", "B", 12)
            pdf.cell(0, 8, _latin1(section.heading), new_x="LMARGIN", new_y="NEXT")
        if section.headers:
            _header(pdf, widths, section.headers)
        for values in section.rows:
            if pdf.get_y() > pdf.h - 27:
                pdf.add_page()
                _header(pdf, widths, section.headers)
            _row(pdf, widths, values)
        if section.total is not None:
            label = f"{section.total_label or 'Total'}  {section.total}"
            pdf.set_font("Helvetica", "B", 10)
            pdf.cell(0, 8, _latin1(label), align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)

    response = HttpResponse(bytes(pdf.output()), content_type="application/pdf")
    return attachment(response, filename)
