# Spec: equipment register

About one page. Reused vs New. Gaps go under Decisions and assumptions. No extra product requirements.

## Goal

Add an equipment register to the starter. A team keeps its own items. The starter has no equipment code.

## Reused

- Teams, roles, `@team_required`, `@role_required`, `TeamScopedModel`, `for_team()`
- `TableSpec` / `data_table.html` for search, sort, category and status filters, paging
- `DaisyFormMixin`, `form_fields.html`, `base.html`, `403.html`
- `next_number(team, prefix="EQ", width=4)` inside the same `transaction.atomic()` as the save
- `parse_money` / `Decimal` / `format_aud`. Never use float.
- Import: `ImportSpec`, `preview`, `load_preview`, `confirm`, `undo`; parsers `parse_au_date`, files `parse_money`, `parse_choice`, `parse_text`
- Export: `export_xlsx`, `export_csv`
- PDF: `render_pdf` + `Section`
- Audit: `record`, `diff`, `model_to_dict`, history include
- Worked example shape: `apps/examples` views, templates, tests
- Stretch only if everything else is done: `get_invoice_extractor()` fake; tests stay on fake

## New

App `apps.equipment`.

Each item: auto asset number per team (`EQ-0001`), required name, category (`Computer` / `Vehicle` / `Tool` / `Furniture`), location, purchase date, GST-inclusive price, status (`In use` / `Under repair` / `Retired`).

- List: search, sort, filter by category and status, page
- Members and admins: add, edit, import, export Excel and CSV
- Admins only: delete, with a confirmation page
- Viewers: see the register and the PDF; cannot change anything
- Import `equipment-sample.xlsx`: preview with problem rows and reasons; confirm good rows; undo the batch
- PDF: one page, grouped by category, category subtotal, total purchase value
- Audit every change, including import, undo, and export
- Tests next to the app, same kinds as the suppliers example: roles, cross-team 404, delete confirm, import rules, audit

## Import rules

- Messy / differently named columns via aliases (`Description`, `Type`, `Date Purchased`, `Price`, `State`, plus the field names)
- No recognisable header: reject the file
- Skip a row with a reason: missing name; date unreadable or in the future; unknown category or status; price unreadable or `≤ 0`; duplicate
- Duplicate = same name + purchase date + location, case- and space-insensitive, in the file or already in this team’s register
- Prices already include GST; no conversion
- Blank status → `In use`; blank location allowed
- Preview before save; undo after confirm

## Decisions and assumptions

- Purchase date and price are required on add/edit. Name is required. Location may be blank.
- Asset number is assigned on create and is not edited.
- Duplicate rule is specified for import. Add/edit will also reject that same key so the register cannot hold two identical items.
- “Future” means after today’s date in `Australia/Sydney`.
- Stale edits: the edit form carries the loaded `updated_at`; a mismatch is rejected, not overwritten.
- Empty list tells the user to add or import.
- Stretch goal is out of scope unless the core list is done and tested.
- If time runs short, cut stretch, then PDF, then export, and report the cut.

## Out of scope

Anything not in the trial brief.
