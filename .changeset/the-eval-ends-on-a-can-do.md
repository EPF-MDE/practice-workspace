---
"practice-workspace": patch
---

The Eval ends on what the Student showed. After their last answer, or when their session closes first, a Student sees each question they answered, as its point's statement with their own answer under it, chooses one, and finishes "I can ..." in their own words. The last screen shows that sentence and its proof, large, then the debrief and the Feedback Letter. It says that the Instructor has not read the answers yet, and shows no level, no expectation and no question's wording.

The question screen is quieter: the time in whole minutes, as a guide, one line for the place, no Defocus counter, and a link field that shows when the question calls for a link, and behind "Add a link" otherwise. What is recorded does not change.

**For a Course:** there is nothing to set. Read your points' statements as a Student will at the end of their Eval. The Store takes a new entry kind, `can-do`, with the Question set's version, the question's number and the sentence, `i_can`: one more write per Student, so at most 760 for a Group of 20 and 802 with one Student in a Solo session beside it. An older Engine leaves these entries out. The API adds `GET /api/eval/ending` and `POST /api/eval/can-do`, which answer once a Student's Eval is over, and `calls_for_a_link` on a question, which no longer holds `competency_title`.
