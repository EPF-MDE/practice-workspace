---
"practice-workspace": patch
---

Before the first question of the Eval, a Student reads the rules screen, with the Course folder's `rules` text from `eval.toml`, then tries the page on a sample question: they paste their Evidence Project's link, try pasting into the answer and declare a short Defocus. The sample is never stored, proposed on nor counted, and the first question's clock starts only after it. A Student who has already stored an answer goes straight to their question.

**For a Course:** the Eval API has a new endpoint, `POST /api/eval/passed`, and `GET /api/eval/question` can now answer the screens `rules` (with the `rules` text) and `sample`. The `rules` text of `eval.toml` is now shown to Students: check it says how AI is used and what the AI provider may do with what it reads.
