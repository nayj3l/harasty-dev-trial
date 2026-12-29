from apps.files import pdf as pdf_module
from apps.files.pdf import Section, _latin1, render_pdf


def make(rows, **kw):
    return render_pdf(
        "Report", [Section("Things", ["Name", "Amount"], rows, **kw)], "report"
    )


def test_pdf_starts_with_pdf_and_content_type():
    r = make([["a", "$1.00"]], total_label="Total", total="$1.00")
    assert r.content.startswith(b"%PDF")
    assert r["Content-Type"] == "application/pdf"
    assert r["Content-Disposition"] == 'attachment; filename="report.pdf"'


def test_pdf_filename_extension_once():
    r = render_pdf("R", [], "report.pdf")
    assert r["Content-Disposition"] == 'attachment; filename="report.pdf"'


def test_pdf_handles_non_latin1():
    odd = "Café – ‘x’ 🚜"
    r = render_pdf(
        odd, [Section(odd, [odd], [[odd]], total_label=odd, total=odd)], "report"
    )
    assert r.content.startswith(b"%PDF")


def uncompressed(monkeypatch):
    monkeypatch.setattr(pdf_module, "COMPRESS", False)


def test_long_money_value_is_never_truncated(monkeypatch):
    uncompressed(monkeypatch)
    money = "$123,456,789,012.50"
    r = make([["x" * 60, money]])
    assert f"({money})".encode() in r.content


def test_truncated_text_ends_with_ellipsis(monkeypatch):
    uncompressed(monkeypatch)
    r = make([["word " * 60, "$1.00"]])
    assert b"..." in r.content
    assert ("word " * 60).strip().encode() not in r.content


def test_empty_section_renders_only_heading_and_total(monkeypatch):
    uncompressed(monkeypatch)
    r = render_pdf(
        "R",
        [
            Section("Group A", ["Name", "Amt"], [["a", "$1.00"]], "Total", "$1.00"),
            Section("", [], [], "Overall total", "$1.00"),
        ],
        "r",
    )
    assert b"Overall total  $1.00" in r.content
    assert r.content.count(b"(Name)") == 1  # no second, empty table header


def test_latin1_mapping():
    assert _latin1("‘a’ – b…") == "'a' - b..."
    assert _latin1("“q” — z") == '"q" - z'
    assert _latin1("Café 🚜") == "Café ?"
    assert _latin1("a\u00a0b") == "a b"


def test_long_table_paginates():
    rows = [[f"Row {i}", f"${i}.00"] for i in range(200)]
    r = make(rows)
    pages = r.content.count(b"/Type /Page") - r.content.count(b"/Type /Pages")
    assert pages > 1
