---
"practice-workspace": patch
---

An Instance on the GitHub Store reads each Student's Evidence reading record from the Store, with the facts of the Frozen readings and Copied readings it rests on, and reads it again when a Group opens. The Group sessions page names, once a Group is open, each Student with no record or whose record's facts are lost. An Instance in memory still reads the fake records.

**For a Course:** a new command, `uv run python -m app evidence-records FOLDER [--only LOGINS]`, run from `backend/` with the same settings as `python -m app.posting`, writes each Student's record to `FOLDER/<login>.json` for the question generator. It names each Student it cannot write, writes all the others, and exits with 1 when it named any. A copied reading's fact in a record now carries the link that was copied, beside its file. Nothing to do on an existing Instance.
