---
"practice-workspace": patch
---

During the Eval, a Student who leaves the window is asked, on their return, how long they were away and why, before going on; under about 5 seconds it is kept without asking. A reload, a crash, or time away the page could not report counts from its last heartbeat, sent every 15 seconds. Nothing counts while the Group session is paused or while the Student is marked at the desk. Every Defocus is stored with the answer it interrupted.

**For a Course:** the API gains `POST /api/eval/heartbeat`, `POST /api/eval/defocus` and `POST /api/eval/defocus/reason` for the Eval page, and, for the Instructor, `PUT /api/instructor/students/{github_id}/at-the-desk` and `GET /api/instructor/students/{github_id}/defocus`. An Eval answer's stored Defocus, already part of its entry, is now filled. Nothing to do.
