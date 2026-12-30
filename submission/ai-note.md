# AI note

About half a page in total. Use real examples from your own work.

## What the AI got wrong

The first import design treated a blank status as a parse error, because `parse_choice` raises on a blank cell. The brief says a blank status defaults to In use. The starter importer also skips the parser when a cell is blank, so a custom parser alone would not have been enough. The row checker has to fill the default.

The AI also wrote a few lines over the 100 character ruff limit, and used the long dash character in docs and templates. I treated that as a style miss and cleaned it up.

## How I noticed

I read the import helper in `apps/files/importing.py` and saw that blank optional cells become None without calling the parser. Then I ran `uv run ruff check .` and `uv run pytest`. The sample file import was also run against the live app, not only the unit tests.

## What I'd do differently

I would check each starter helper against the brief before accepting generated code. For import, I would write the blank-status and duplicate tests first, then let the AI fill the view. I would also keep a short list of house style rules, including no long dashes in new files.
