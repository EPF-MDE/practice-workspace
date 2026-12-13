---
"practice-workspace": patch
---

The `feedback-letter` plugin writes version 2 of the Feedback Letter, after the Reading Day and before the Eval: for each Competency, the Provisional Band of the Student's validated Evidence reading record, and for each point its level, what was read and where, and what would show at the Eval a point not verified. A Student whose record is only proposed, or who has none, gets no letter, and the report says why. Every version of a Student's letter, version 1 included, is now a revision of their one secret gist, at a link that never changes, and each publication is marked by one comment on their issue in the Store.

**For a Course:** move the plugin's tag to this version. The Course's rules no longer say where a letter is published, only how it is worded. The Instructor's `gh` needs the `gist` scope (`gh auth refresh -s gist`) and an account that can comment on the Store's repository. For a letter sent before this version, the skill asks for its link once, and marks it. Stored data: a Student's issue gains one comment per letter published, posted by the Instructor's account; the Engine skips it, and no entry changes.
