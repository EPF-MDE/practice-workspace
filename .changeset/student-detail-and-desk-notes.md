---
"practice-workspace": patch
---

From a Student's row of the dashboard, the Instructor opens the Student's detail: for each answer, the question, its expectation per level, the answer beside AI's proposal, the quote, the link and whether it was read, the Defocus and their reasons, and the desk notes; the follow-up shown and its answer, or, when the Student was not shown it, the follow-up to ask at the desk; and the Student's latest summary. "At the desk" goes on and off from the row or the detail, and suspends the Student's Defocus while on. A desk note, what was asked at the desk and what settled it, is tied to one answer and makes one Store write; a second one on the same answer keeps the first, and when the Store refuses one, its text stays in the form. No Student ever sees a desk note. The fullest Eval, 19 answers and one desk note, makes at most 39 Store writes.

**For a Course:** the API gains `GET /api/instructor/groups/{group}/students/{github_id}` and `POST /api/instructor/groups/{group}/students/{github_id}/desk-notes`, for the Instructor only, and each dashboard row gains `github_id` and `at_the_desk`. Nothing to do in a Course folder.
