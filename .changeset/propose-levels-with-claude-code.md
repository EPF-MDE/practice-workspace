---
"practice-workspace": patch
---

A new Engine command, `propose-levels`, has Claude Code propose a level for each Eval answer while the Group session runs. It runs on the Instructor's machine, with their own Claude subscription: it takes the answers from the Instance batch by batch, has Claude Code read them with no tool, and hands the reply back. The Dashboard shows the Proposals. When the network or Claude fails, it tries again by itself. It never prints an answer's text.

**For a Course:** set `WORKSPACE_PROPOSALS_KEY` on the Instance, and give it the same value on the Instructor's machine, in the environment or in the `.env` of the Engine's checkout. Install Claude Code on that machine and sign in. Before the first Group session, run `uv run python -m app propose-levels https://<the Instance's address>` in `backend/`, and leave it running; Ctrl-C stops it. Stored data does not change.
