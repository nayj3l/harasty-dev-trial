# Harvest list

"Harvest" means pieces of your work that are worth keeping for the next project: helpers, patterns, tests, prompts or settings you would reuse.

List what you would take with you. Be picky. Five good items beat twenty weak ones.

| Item | Where it is | Why it's reusable | New helper or improvement to an existing one |
|---|---|---|---|
| Duplicate key for name + date + location | `apps/equipment/matching.py` | Same messy matching shows up in other registers | New helper |
| Import row checker with in-file and register duplicates | `apps/equipment/importing.py` | The starter import validates one row at a time; this keeps file-order duplicate checks | New helper |
| Blank status default after parse | `apps/equipment/importing.py` | Starter import does not call the parser on a blank optional cell | Improvement to the import pattern |
| Stale edit check with loaded updated_at | `apps/equipment/forms.py` | Stops a silent overwrite when two people edit the same row | New helper |
| Equipment import tests with a generated workbook | `apps/equipment/tests.py` | Fast way to test messy headers without a fixture file | New test pattern |
