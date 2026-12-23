---
"practice-workspace": patch
---

A Student who cannot sit the Eval with their Group can take it in a Solo session. On the Group sessions page, the Instructor allows it on the Student's name. On the Eval's date, that Student's Eval page shows a button that starts it, whatever the state of their Group's session. They take one break when they want, between two Competencies. The session ends after their last answer, or at midnight in the Course's time zone at the latest. The Dashboard marks them in their Group's rows, and the Debrief leaves them out until they have finished.

**For a Course:** this adds new stored data, a `solo-session` entry in a Student's record. Each one is written when the Instructor allows a Solo session, when the Student starts it, and when their break starts and ends. That makes at most 4 more writes for such a Student. An older Engine skips these entries. Nothing to change in your Course folder: the Eval's date in `eval.toml` and `[calendar] time_zone` set the day.

**For a Course:** the API gains `POST /api/instructor/students/{github_id}/solo-session`, `POST /api/eval/solo-session`, `POST /api/eval/solo-session/break` and `POST /api/eval/solo-session/back`. `GET /api/eval/session` gains a `solo_session` field, `GET /api/instructor/groups` a `students` list per Group, and a Dashboard row a `solo_session` mark. Nothing to change if you use only the Engine's own pages.
