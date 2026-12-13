---
"practice-workspace": patch
---

A Course folder can describe its Eval, in an optional `eval.toml`. The Engine checks it at start, and refuses to start, naming every problem, when it is incomplete or inconsistent. Nothing of it is served to a Student yet.

**For a Course:** to describe your Eval, add `eval.toml` beside `course.toml`; without it, your Instance starts as before. [`demo-course/eval.toml`](https://github.com/EPF-MDE/practice-workspace/blob/main/demo-course/eval.toml) is a complete example. It holds:

- `date`, the Eval's day (`2099-04-20`), on or after the Reading Day;
- `break_after`, the Competency after which the break falls: `"C1"` or `"C2"`;
- `rules`, the text of the rules screen, including how AI is used and what the AI provider may do with what it reads;
- `[minutes]`, the minutes of each of `C1`, `C2` and `C3` at the Eval;
- `[question_types]`, for each level id of your Scale, its question type: `"show"`, `"apply-to-the-evidence-project"` or `"on-the-course-material"`;
- one `[[groups]]` per Group of `course.toml`, with its `name`, its `session` time (`09:00:00`, in the Course's time zone), then, for each of `C1`, `C2` and `C3`, a `[groups.common_questions.C1]` table with the `point` it aims at (such as `"C1.b"`, a point of that Competency) and its `wording`, the same word for word for every Student of the Group, and a `[groups.changed_constraint]` table with `towards`, the Competency it points towards, and its `wording`.

Run `uv run python -m app verify <course folder>` from `backend/` to check it before your Instance starts on it.
