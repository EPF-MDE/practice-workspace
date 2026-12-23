---
"practice-workspace": patch
---

During the Eval, a line above the Dashboard's table says when Claude Code last asked for a batch, or that it has not asked since the Instance started, and how many of the Group's answers wait for a Proposal. An Instructor who forgot to start `propose-levels`, or whose machine dropped out, sees it there. The count includes the answers Claude Code is reading and those of a Student in a Solo session.

**For a Course:** `GET /api/instructor/groups/{group}/dashboard` gains `proposals`, with `last_batch_asked_seconds_ago` and `answers_waiting`. There is nothing to do.
