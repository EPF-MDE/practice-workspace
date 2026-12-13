---
"practice-workspace": patch
---

An Engine command, `uv run python -m app.posting question-sets FOLDER`, posts one Question set per Student to the Store from `FOLDER/<login>.json`, as the Store's App, with `--only` for named Students and `--dry-run` to write nothing. It prints who was done and who failed, and paces its writes under GitHub's limits.

**For a Course:** nothing to set up beyond what the Repository reading's batch already uses: the Instructor runs it on their own machine with the Instance settings `WORKSPACE_COURSE_FOLDER`, `WORKSPACE_ROSTER_FILE` or `WORKSPACE_REPOSITORY`, and `WORKSPACE_STORE_APP_*`. Each file is a Question set's JSON; a later run for a Student supersedes their set.
