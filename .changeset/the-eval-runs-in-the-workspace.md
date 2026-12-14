---
"practice-workspace": minor
---

The Practice workspace can now run the Eval, for a Course folder that describes it in `eval.toml`: the Instructor opens each Group's session, each Student answers their own question set, and the Instructor's page follows them live, with AI's proposal for each answer when the Instance settings name an AI provider. The sets come from a new plugin, `question-generator`, and rest on each Student's Evidence reading record, which the Store now keeps: the levels proposed from what was read of their evidence, then validated or corrected by the Instructor. The `feedback-letter` plugin prepares that record and writes version 2 of the Feedback Letter from it, once it is validated.
