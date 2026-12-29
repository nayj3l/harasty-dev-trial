# Catalogue: what already exists

**Check here before writing anything.** If a helper below does the job, use it. Writing your own is a mark against you.

## Helpers

| Need | Use | Path |
|---|---|---|
| Audit a change | `record(request, "created", obj)`; for edits `record(request, "updated", obj, diff(before, after))`, where `before` and `after` are dicts, e.g. from `model_to_dict(obj, fields=[...])` | `apps/audit/log.py` |
| Show record history | `{% include "audit/history.html" with obj=obj %}` | `templates/audit/history.html` |
| List page | Define `SUPPLIER_TABLE = TableSpec(Supplier, columns=[Column("name", "Name", link=True), ...], search_fields=["name"], filters=[Filter("active", "Status", [("True", "Active"), ("False", "Inactive")])], default_sort="name")` (see `apps/examples/tables.py`). In the view: `table = SPEC.build(request, qs)`. In the template: `{% include "tables/data_table.html" with table=table row_url_name="app:detail" %}` | `apps/tables/` |
| Table columns | `Column(field, label, link=True)` makes the cell a link to the row's detail page; `format="aud"` or `format="date"` formats money and dates | `apps/tables/` |
| Parse money | `parse_money("$1,234.50")` returns `Decimal("1234.50")` (raises `MoneyError`) | `apps/money/` |
| GST | `gst_from_inclusive(Decimal("110"))` and `ex_gst(Decimal("110"))`, at 10% | `apps/money/` |
| Show money | `format_aud(x)` gives `$1,234.50`; in templates `{% load money %}{{ x\|aud }}` | `apps/money/` |
| Numbering | `next_number(team, prefix="EQ", width=4)` gives `EQ-0001`, per team, gap-free, as long as you call `next_number` inside the same `transaction.atomic()` as the save that uses the number | `apps/numbering/` |
| Excel import | `ImportSpec(columns=[Column(field, aliases=[...], parser=..., required=False)], row_validator=fn(values, team) -> [messages])` (the validator is called once per row, in file order). Upload view: `p = preview(file, spec, request)`. The preview has `token`, `header_row`, `rows`, `good_rows`, `error_rows` (also `errors`) and `unmatched_headers`. Put `p.token` in a hidden field on the preview page. The confirm POST calls `p = load_preview(token, request)`, then `batch = confirm(p, request, create_fn)`. Later `undo(batch, request)` (raises `ImportAlreadyUndone` if done twice). A file with no usable header raises `ImportFileError`. `confirm` also raises `ImportFileError` if there are no good rows or the import was already confirmed. `load_preview` raises `Http404` if the token is unknown, expired or another team's. Import history is the `ImportBatch` model in `apps/files/models.py`: `ImportBatch.objects.for_team(request.team)` | `apps/files/importing.py` |
| Parse cells | `parse_au_date(v)`, `parse_money(v)` (for import parsers use this one, not `apps.money`'s: its errors are friendly cell messages), `parse_choice(choices)(v)` raise `ParseError`; `parse_text(v)` never raises | `apps/files/parsers.py` |
| Export | `export_xlsx(qs, [("name", "Name")], "suppliers")` and `export_csv(...)` return an `HttpResponse` | `apps/files/exporting.py` |
| PDF | `render_pdf("Title", [Section(heading, headers, rows, total_label, total)], "report")` returns an `HttpResponse`. Rows and totals are strings, so format money with `format_aud` first | `apps/files/pdf.py` |
| Read an invoice | `get_invoice_extractor().extract(pdf_bytes)` returns an `InvoiceDraft` for a person to check. The default is a fake | `apps/ai/` |

Notes:
- `apps.tables.Column` and `apps.files.importing.Column` are different classes. Import each by its module (`from apps.tables import Column`, `from apps.files.importing import Column`) and alias one if you need both.
- Import's `preview` takes the request as its third argument: `preview(file, spec, request)`.
- The importer finds the header row itself and matches column names by alias, ignoring case and spaces.
- The fake extractor returns `settings.FAKE_INVOICE_DRAFT` and never reads the PDF. Tests can change it with `@override_settings`.

## Roles and teams

| Helper | Use | Path |
|---|---|---|
| `Role` | `Role.VIEWER`, `Role.MEMBER`, `Role.ADMIN` (admin is highest) | `apps/teams/roles.py` |
| `@team_required` | logged in, with `request.team` set | `apps/teams/decorators.py` |
| `@role_required(Role.MEMBER)` | that role or higher | `apps/teams/decorators.py` |
| `has_role(user, team, Role.ADMIN)` | for logic outside views | `apps/teams/roles.py` |
| `{% load teams %}{% if request\|has_role:"admin" %}` | template filter; accepts `admin`, `member` or `viewer` in any case, true if the user has that role or higher | `apps/teams/templatetags/teams.py` |
| `TeamScopedModel` | base class for team data. `Model.objects.for_team(request.team)` | `apps/teams/models.py` |

In templates, `team`, `role`, `is_admin` and `can_edit` are always available, so `{% if is_admin %}` and `{% if can_edit %}` work without the filter. Don't name your own context variable `team`.

## Forms and pages

- `DaisyFormMixin` gives form widgets the DaisyUI classes: `class MyForm(DaisyFormMixin, forms.ModelForm)` (`apps/examples/forms.py`).
- `{% include "includes/form_fields.html" with form=form %}` draws every field with its errors (`templates/includes/form_fields.html`).
- `templates/403.html` is the "not allowed" page. Raise `PermissionDenied` or use `@role_required`.
- `templates/base.html` is the layout. Fill in the `title`, `heading`, `content` and `actions` blocks.

## Demo data

`uv run python manage.py seed_demo` creates the teams, the four demo users and some suppliers. It is safe to run again.

## Worked example

`apps/examples` is a small Suppliers module: a list, add and edit forms, admin-only delete with a confirmation page, audit entries and export. Read it to see how a module looks here. It deliberately does not use import, numbering, PDF or AI. Using those is up to you.
