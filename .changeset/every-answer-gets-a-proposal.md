---
"practice-workspace": patch
---

Every Eval answer a Student sends joins a queue, and the Proposer reads them in batches, one call at most every minimum interval, to store a Proposal for each: a level of the Scale, or "yes / not yet" for a _justification_ question and the changed constraint, a quote checked word for word against the answer, the _borderline_ and _strong after Defocus_ flags, and the Student's summary. Proposals are written at a steady pace that leaves room for Students' answers under GitHub's limits, and no Student sees one or waits for one. After a restart, or once a Group session is closed, stored answers without a Proposal are queued again. Only a fake Proposer is built yet: a local Instance with fake sign-in uses it, and a Course's Instance proposes nothing until the AI provider comes.

**For a Course:** new Instance settings. `WORKSPACE_PROPOSER` is `auto` (the fake with fake sign-in, none otherwise), `fake` or `off`. `WORKSPACE_PROPOSER_MINIMUM_INTERVAL_SECONDS` (35 by default) and `WORKSPACE_PROPOSER_TOKEN_BUDGET_PER_CALL` (60000) are to be set from the AI provider's published limits. `WORKSPACE_PROPOSAL_BORDERLINE_BELOW` (0.3) and `WORKSPACE_PROPOSAL_LONG_DEFOCUS_SECONDS` (120) are the flags' thresholds. Nothing to do yet: the defaults hold until the AI provider is set.
