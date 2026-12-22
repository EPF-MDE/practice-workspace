---
"practice-workspace": patch
---

The Eval no longer has a changed constraint, the last, optional question for Students aiming at the top Band. A Student who sends their last answer goes straight to the end screen, and only a _justification_ question is still proposed as "yes" or "not yet".

**For a Course:** remove `[groups.changed_constraint]` from every `[[groups]]` of `eval.toml`, in the same change as the new version: `verify`, and an Instance at start, refuse a Course folder that still has one, and say to remove it. A question set written before must be written again: one that holds a `changed-constraint` question is reported by the validator and refused when posted, and one already in the Store is skipped as if it was never sent. In the API, `POST /api/eval/choice` and the screen `changed-constraint-or-finish` are gone.
