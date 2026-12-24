---
"practice-workspace": patch
---

The `feedback-letter` plugin builds version 3 of the Feedback Letter, sent after the Eval: each Competency's final Band, what each point's final level rests on, and one next step. The skill first proposes each point's final level in the chat, one Student at a time, from the Reading Day level, the Student's Eval answer, the Desk notes and AI's Proposal; the Instructor validates or corrects them, and only then is the letter drafted. Every version of the letter now reads its points from the Course folder alone, no longer from moodle-publisher's grid.

**For a Course:** the letter now reads its points, their order and their statements from the Course folder alone, and `publisher.json` is no longer needed: check that the Course folder's points match what your Students see elsewhere, such as on Moodle. Once the Eval is over, ask `/feedback-letter:feedback-letter` for version 3.
