---
"practice-workspace": patch
---

Each question of the Eval asks the Student for one thing. The Validator replaces a question whose wording, Follow-up or fallback wording holds more than one question mark or a numbered list, and its own Fallback questions now ask one thing too, in the second person. In each Competency, the two drawn questions are asked from the course material to the Student's own work: `course-material`, then `apply`, then `show`. The `question-generator` plugin writes them that way, and its Follow-ups, not its questions, ask whether the Student understands what they made.

**For a Course:** an `eval.toml` with a common question that holds more than one question mark or a numbered list is now refused, and the Instance does not start on it. Before you upgrade, reword each one so that it asks one thing, and list the data it gives with letters or bullets. `python -m app verify <Course folder>` names each one left. Move the `question-generator` plugin to the same version. A question set already in the Store is served as it was written: write it again, before the Group's session, to give it the new order and wordings.
