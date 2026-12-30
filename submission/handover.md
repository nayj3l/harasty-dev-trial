# Handover

Write this for a developer who picks up your work tomorrow. Keep it short.

## State of the work

The equipment register works for a team: list, search, sort, filters, paging, add, edit, admin delete with confirm, Excel import with preview and undo, Excel and CSV export, PDF report, and audit history.

The stretch goal, invoice PDF to a draft item, is not started. I cut it because the remaining clock was short. PDF and export are done.

Walkthrough recording still needs to be spoken, uploaded, and linked.

## How to run it

```text
uv sync
uv run python manage.py migrate
uv run python manage.py seed_demo
uv run python manage.py runserver
uv run pytest
uv run ruff check .
```

Open http://127.0.0.1:8000/ and sign in as `member@demo.test` with password `trial-pass-123`.

## Known issues

- Stretch invoice upload is not built.
- Walkthrough video is not uploaded yet.
- Empty location shows as `-` on the detail page.
- Import undo deletes imported rows even if they were edited later. That is how the starter undo helper works.

## Next task

Record the walkthrough, upload it with view sharing, and put the link in `submission/SUBMISSION.md`. After that, the invoice stretch goal is the next feature.
