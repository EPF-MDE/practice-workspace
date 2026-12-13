---
"practice-workspace": patch
---

In the Eval, a Student who answers a *show* question with a link, the one they send or the one in their Self-assessment, is asked its follow-up, written ahead in their Question set, as an answer of its own. After the last Competency, they take the Group's changed constraint or finish, and both lead to the end screen.

**For a Course:** the Eval's API changes. `GET /api/eval/question` says what is asked (`asked`: `question`, `follow-up` or `changed-constraint`) and, for a follow-up, the `link` it is about; `POST /api/eval/answer` takes `follow_up`; a new screen, `changed-constraint-or-finish`, is answered with `POST /api/eval/choice`. Nothing to do: a Question set's follow-ups and changed constraint are read as already posted.
