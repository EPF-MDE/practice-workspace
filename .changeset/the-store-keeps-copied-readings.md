---
"practice-workspace": patch
---

The Store keeps copied readings: what was read, from a copy on the Instructor's machine, of a link the Repository reading does not read. An Engine command, `uv run python -m app.posting copied-readings FOLDER`, posts them from `FOLDER/<login>.json`, with the same `--only`, `--dry-run`, report and pace as Question sets. It refuses a Student's whole file when a point, a Competency or the Student is unknown, when a hash or a date is missing, when a fact names a file that is not on the list, or when a file's path is absolute or climbs out of the copy. No page shows or counts them.

**For a Course:** stored data gains a folder of the data branch, `copied-readings/<login>/`, one new file per copied reading posted, never written over. It holds the link, the date of the copy, each file's path and SHA-256 hash, and the facts; the copied files stay on the Instructor's machine. Nothing to set, and everything already stored reads as before. Each file to post is `{"readings": [...]}`, one copied reading per link.
