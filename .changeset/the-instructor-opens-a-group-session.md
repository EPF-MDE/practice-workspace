---
"practice-workspace": patch
---

The Instructor signs in with GitHub and opens, pauses, resumes and closes each Group's session of the Eval at `/instructor`, where they sign out too. An Instructor who is not on the Roster lands there from `/`, `/eval` and the sign-in page. A Student's page at `/eval` says when their Group's session opens, in the Course's time, and follows it within a few seconds, without a reload. A Course folder without `eval.toml` has neither page.

**For a Course:** a new Instance setting, `WORKSPACE_INSTRUCTOR_GITHUB_ID`, holds the Instructor's numeric GitHub id. They need not be on the Roster. Without it, nobody is the Instructor and the Practice runs as before. A Group session is held in the Instance's memory and never written to the Store: a restart sets every Group back to not open.
