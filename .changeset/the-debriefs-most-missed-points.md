---
"practice-workspace": patch
---

From a Group session's last 45 minutes, and once it is closed, the Instructor's dashboard lists the Group's most missed points for the debrief, with how many Students missed each, naming none, and how many answers still wait for a proposal.

**For a Course:** a new Instance setting, `WORKSPACE_DEBRIEF_MINUTES_BEFORE_THE_END` (45 by default): how long before the session's planned end the list shows. The end is planned from the Group's opening, adding the minutes of every Competency in `eval.toml` and every pause. Nothing to do unless another length suits.
