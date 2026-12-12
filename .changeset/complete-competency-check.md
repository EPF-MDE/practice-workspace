---
"practice-workspace": patch
_:
  pr: 245
---

A Step with a Competency Check can be sent only once every field is answered, its text fields included: it is sent once, so a question left blank stayed blank for good. Until then "Send my answer" is disabled and a line beside it says why; once one field is answered, it also names those still missing, such as `Still to answer: “Why that order?”, “Your estimate”`. The line is hidden once the workspace has closed. Other Steps can still be sent with one field answered.

**For a Course:** nothing to change in your content. On a Step holding a field with `correct=`, no field can be marked optional: put a question Students may skip in a Step of its own, with `optional=yes`. Answers already stored, incomplete ones included, stay as they are and cannot be completed. If a test or script of yours calls the API, `POST /api/competencies/{c}/steps/{step}/answer` now answers 422, names the blank fields by id and stores nothing when such a Step is incomplete. Each Step the API returns gains a boolean, `has_competency_check`.
