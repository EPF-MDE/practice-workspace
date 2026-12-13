---
"practice-workspace": patch
---

The Store keeps copied readings: what was read, from a copy on the Instructor's machine, of a link the Repository reading does not read. An Engine command, `uv run python -m app.posting copied-readings FOLDER`, posts them from `FOLDER/<login>.json`, with the same `--only`, `--dry-run`, report and pace as Question sets. It refuses a Student's whole file when a point, a Competency or the Student is unknown, when a hash or a date is missing, when a fact names a file that is not on the list, or when a file's path is absolute or climbs out of the copy. No page shows or counts them.

An Evidence reading's record can rest on copied readings as well as on frozen Repository readings: its file names them by path, in `copied_readings`. The command refuses by name a path that does not exist, is another Student's, or was copied before the Reading Day. A record can also say that the Student gave nothing to read, with `nothing_to_read`; it is refused for a Student who has a stored or a copied reading, and `read-repositories` still reads a Student whose record says so.

**For a Course:** stored data gains a folder of the data branch, `copied-readings/<login>/`, one new file per copied reading posted, never written over. It holds the link, the date of the copy, each file's path and SHA-256 hash, and the facts; the copied files stay on the Instructor's machine. The `evidence-record` entry gains two optional fields, `copied_readings` and `nothing_to_read`. Nothing to set, and everything already stored reads as before. Each file to post is `{"readings": [...]}`, one copied reading per link.
