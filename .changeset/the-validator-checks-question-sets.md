---
"practice-workspace": patch
---

An Engine command, `uv run python -m app.validator SETS --records RECORDS --out OUT`, checks each Student's Question set against the Course folder and their Evidence reading record, with no AI call, and writes to `OUT` a set that passes: each question that fails is replaced by a fallback question built from its point's `proof` and _to get there_. It reports each question replaced, and each Student whose set cannot be built, with the reason. The Demo course's points now hold invented Banding Anchors.

**For a Course:** each point's Banding Anchor goes in a `::: instructor` block inside its `::: point` block, where the Instance drops it as before and only this command reads it. A set may add, beside its questions, `promised` (the points the Evidence Plan promises), `settled` (a point already settled, so its Competency draws one question) and `without_a_link` (the points with no link in the Self-assessment, whose _show_ question then carries its fallback wording only, with no written follow-up). Run it on the Instructor's machine with `WORKSPACE_COURSE_FOLDER` and `WORKSPACE_ROSTER_FILE` (or the data branch's Roster), before posting `OUT` with `python -m app.posting question-sets OUT`.
