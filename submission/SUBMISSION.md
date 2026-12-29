# Submission checklist

Fill this in as you go. Hand it back with your repo. The test is capped at 16 paid hours.

## What to hand back

| Item | Where it goes | Done |
|---|---|---|
| The repo | Your own private GitHub repo, with the reviewers added as collaborators (usernames are in the email you received) | [ ] |
| Spec | `docs/spec.md` | [ ] |
| Plan | `docs/plan.md` | [ ] |
| Time log | `submission/time-log.md` | [ ] |
| AI note | `submission/ai-note.md` (about half a page) | [ ] |
| Harvest list | `submission/harvest-list.md` | [ ] |
| Handover | `submission/handover.md` | [ ] |
| AI sessions | `submission/ai-sessions/` (see the README in that folder) | [ ] |
| Screen recording | 10 minutes or less, uploaded to Google Drive (or similar) with link sharing on. Link below | [ ] |

Recording link: <paste link here>

When everything is pushed, email the reviewer, copying the trial coordinator, with your repo link and your recording link.

## Requirements done

List each requirement from the brief in your own words, and put done, partly or not started against it.

| Requirement | Status |
|---|---|
| | |

## If time runs short

Cut in this order and say what you cut: the stretch goal first, then the PDF report, then export. Being honest about the cut is scored. The cut itself is not.

## Put your repo on GitHub

1. Create a new repo on GitHub in your own account. Set it to **Private**.
2. In your project folder, add it as a remote and push:
   `git remote add origin <your repo url>` then `git push -u origin main`
3. On GitHub, go to Settings > Collaborators > Add people. Add each reviewer username from the email.
4. Open the repo in a private window, or ask a friend, to check you can see it and the public cannot.

Before you push:

- Check no secrets, API keys or real client data are committed. Look at `.env` files, settings files and test data.
- `uv run pytest` and `uv run ruff check .` should pass. If they do not, say why in the section below.

## What is unfinished or not working

Be plain. List anything that is missing, broken, untested or faked. Say what you cut and why. Say what you would check first if you had another day.

-
