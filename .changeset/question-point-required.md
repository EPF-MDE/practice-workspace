---
"practice-workspace": patch
---

Every question of a Question set is on a point, and the engine no longer allows for one that is not.

**For a Course:** posting Question sets now refuses a set with a question that has no `point`, where before only the Validator refused one. The Dashboard API's `point` on each question is now always a string, never null. A Question set you write as `writing-a-set.md` says already gives each question its point, so there is nothing to change.
