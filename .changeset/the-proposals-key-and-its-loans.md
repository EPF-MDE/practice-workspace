---
"practice-workspace": patch
---

An Instance can now lend its Eval answers to a program on the Instructor's machine, which proposes their levels in place of the AI provider. The program takes the next batch, with the instructions to follow, and hands back the raw reply; the Instance checks each level, verdict and quote as it does the provider's, and the Dashboard shows the Proposals. The Instance puts no Student's name, login, id or Reading Day level in a batch, but a Student's own answer or link can hold a name. A batch that gets no reply is lent again after 3 minutes, a late reply still counts, and the first valid Proposal of an answer wins. The program itself comes in a later change.

**For a Course:** a new Instance setting, `WORKSPACE_PROPOSALS_KEY`, empty by default. Nothing to do yet: leave it empty until the program is there, since with `WORKSPACE_PROPOSER` on `auto` a key takes the place of the AI provider, and the answers then wait for the program. When you set it, use a long random value, such as the output of `openssl rand -hex 32`, and a different one for each Instance. It opens two new routes, `POST /api/proposals/batches` and `POST /api/proposals/batches/{id}/reply`, and no other; without it they answer 404. Stored data does not change.
