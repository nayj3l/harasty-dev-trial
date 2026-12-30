# Submission checklist

Fill this in as you go. Hand it back with your repo. The test is capped at 16 paid hours.

## What to hand back

| Item | Where it goes | Done |
|---|---|---|
| The repo | Your own private GitHub repo, with the reviewers added as collaborators (usernames are in the email you received) | [x] |
| Spec | `docs/spec.md` | [x] |
| Plan | `docs/plan.md` | [x] |
| Time log | `submission/time-log.md` | [x] |
| AI note | `submission/ai-note.md` (about half a page) | [x] |
| Harvest list | `submission/harvest-list.md` | [x] |
| Handover | `submission/handover.md` | [x] |
| AI sessions | `submission/ai-sessions/` (see the README in that folder) | [x] |
| Screen recording | 10 minutes or less, uploaded to Google Drive (or similar) with link sharing on. Link below | [ ] |

Recording link: not uploaded yet.

When everything is pushed, email the reviewer, copying the trial coordinator, with your repo link and your recording link.

## Requirements done

| Requirement | Status |
|---|---|
| New equipment module on the starter | done |
| Asset number per team, like EQ-0001 | done |
| Name, category, location, purchase date, GST price, status | done |
| List with search, sort, category and status filters, paging | done |
| Members and admins can add and edit | done |
| Only admins can delete, with confirmation | done |
| Viewers can see the register and cannot change it | done |
| Another team cannot see this team's items | done |
| Excel import with preview, problem reasons, confirm, undo | done |
| Messy column names, skip bad rows, reject file with no header | done |
| Duplicate is name + purchase date + location | done |
| Blank status becomes In use; blank location allowed | done |
| Export to Excel and CSV | done |
| One-page PDF by category with subtotals and total | done |
| Audit every change, including import, undo, and export | done |
| Tests for roles, teams, import, and audit | done |
| Stretch: invoice PDF to a draft item | not started, cut |

## If time runs short

Cut in this order and say what you cut: the stretch goal first, then the PDF report, then export. Being honest about the cut is scored. The cut itself is not.

Cut: stretch goal only. PDF and export are done.

## Put your repo on GitHub

1. Create a new repo on GitHub in your own account. Set it to **Private**.
2. In your project folder, add it as a remote and push:
   `git remote add origin <your repo url>` then `git push -u origin main`
3. On GitHub, go to Settings > Collaborators > Add people. Add each reviewer username from the email.
4. Open the repo in a private window, or ask a friend, to check you can see it and the public cannot.

Repo: https://github.com/nayj3l/harasty-dev-trial

Before you push:

- Check no secrets, API keys or real client data are committed. Look at `.env` files, settings files and test data.
- `uv run pytest` and `uv run ruff check .` should pass. If they do not, say why in the section below.

## What is unfinished or not working

- Stretch invoice upload is not built.
- Walkthrough video is not recorded or uploaded yet.
- If I had another day I would add the invoice draft flow with the fake extractor, and keep tests off any real AI service.
