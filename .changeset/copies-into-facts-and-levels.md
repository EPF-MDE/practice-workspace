---
"practice-workspace": patch
---

The `feedback-letter` plugin reads the copies it makes. `copy-evidence` now starts the transcription, has one subagent per Student read their copy into facts, each with its file, its minute in a video or a sound, whose work it is and what ties it to the Student, and posts them as Copied readings with `python -m app.posting copied-readings`. A Student with a video still to transcribe is named and not posted: run the skill again once the script has ended. `evidence-reading` proposes the levels from those facts too, alone or with a Repository reading's, by the same rules; it gives no record to a Student who still waits for a Copied reading, and records that there was nothing to read for one who gave nothing.

**For a Course:** move the plugin's tag to this version, and keep the Engine's checkout at this version too: `copy-evidence` posts with `python -m app.posting copied-readings`. Stored data: a fact in a record's file may carry `file` and `minute`, where it was seen in a copy; everything already stored reads as before.
