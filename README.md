# Dev trial starter

This is a small Django starter for a paid trial. You build on it, and the reviewer reads what you hand back.

- The work is for assessment only.
- Everything in the starter is demo data. There is no real client data here.
- Nothing here needs a particular AI tool. Use what you normally use.

## Setting up

The setup steps, including the option with nothing to install, are in the **Setup guide** PDF attached to your welcome email.

## Demo logins

The password for every login is `trial-pass-123`.

| Email | Team | Role |
|---|---|---|
| admin@demo.test | Demo Co | admin |
| member@demo.test | Demo Co | member |
| viewer@demo.test | Demo Co | viewer |
| other@demo.test | Other Co | admin |

Use `other@demo.test` to check that one team can never see another team's data.

## What each role can do

- **viewer**: look at pages. Nothing can be changed.
- **member**: everything a viewer can do, plus add and edit.
- **admin**: everything a member can do, plus delete.

## Folder map

- `apps/accounts/`: login, logout and password reset.
- `apps/teams/`: teams, roles, the `request.team` setup and the `seed_demo` command.
- `apps/audit/`: the audit log and the history include.
- `apps/tables/`: list pages with search, sort, filters and paging.
- `apps/money/`: money parsing, GST and `$1,234.50` formatting.
- `apps/numbering/`: gap-free numbers per team, like `EQ-0001`.
- `apps/files/`: Excel import (preview, confirm, undo), Excel and CSV export, one-page PDFs.
- `apps/ai/`: an invoice reader interface with a fake that works offline.
- `apps/examples/`: a small Suppliers module, with its tests in `apps/examples/tests.py`, that shows how a module is built and tested here.
- `templates/`: the page layout and shared includes.
- `tests/`: the starter's own tests. Put your tests next to your app, the way `apps/examples/tests.py` does.
- `docs/`: not included. Create it for your `spec.md` and `plan.md`.
- `submission/`: the files you fill in and hand back. Added with the docs.
- `sample-data/`: files to try the import with. Added with the docs.

## Where to start

Start with your welcome email: watch the short video, then read the PDFs attached to it, beginning with the trial brief (and the starter tour if Django is new to you). `CATALOGUE.md` here lists what the starter already has, so check it before you write anything.

## Notes

- The `SECRET_KEY` and `DEBUG=True` in `config/settings.py` are for local use only. Do not deploy this as it stands.
- The pages load Tailwind and DaisyUI from a CDN, so they need an internet connection to look right.
