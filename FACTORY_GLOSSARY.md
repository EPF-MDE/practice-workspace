# Software Factory

The language of the agent runs that build the Engine. The Engine's own language is in [GLOSSARY.md](./GLOSSARY.md), and [GLOSSARY-MAP.md](./GLOSSARY-MAP.md) lists every glossary, with the same rules: use these words, and none on an _Avoid_ list.

## Language

**Software Factory**: The agent runs that work on the Engine's own issues and pull requests: GitHub Actions workflows that a label starts, each running an agent script in `.sandcastle/`. It implements and reviews; a pull request that is a two-way Door merges once its review passes, and a person merges every other one. _Avoid_: bot, pipeline

**Door**: What a pull request's body says merging it would be, on its `**Door:**` line: two-way when it can be walked back, one-way when it cannot. A two-way Door goes into the merge queue once its review passes, without a person; `scripts/door.jq` and the review overrule a two-way claim the diff belies (ADR-0019). _Avoid_: risk level

**Delta review**: A review that reads only what changed on a pull request since the last head whose review passed: the `git range-diff` after a rebase, else the `git diff` of the commits added on top. A branch is rebased onto its base, never merged with it: a merge commit since that head means the full review. It runs only when that delta is at most 150 changed lines and `npm run check` passes on the new head; otherwise the full review reads the whole pull request again. Its question is whether the conflict resolution or the fix is faithful to both sides, and whether it breaks a standard. _Avoid_: incremental review, partial review

**Agent slot**: One of the places, two unless the repository variable `AGENT_SLOTS` says otherwise, the Software Factory has for an agent run talking to Claude at once. An agent job waits for one before its agent starts, and holds it until the job ends (ADR-0018). _Avoid_: semaphore

**Blocking finding**: A finding a review left, not fixed, about a stored format, security or what a Student sees; a wrong Door line always is one. It fails `agent-review` and waits on its thread for a person's answer. Any other finding a review leaves becomes an issue, and the pull request goes on (ADR-0019). _Avoid_: blocker, critical finding

**Stop**: A place where a factory pull request waits for a person: a Blocking finding, `merge:by-hand`, or `agent:blocked`. A run that leaves one or more tells the pull request's author in one comment by github-actions[bot], with what each stop asks of them, since GitHub notifies no account of the comments the factory posts as the author. _Avoid_: halt, pause

**Changeset**: A file in `.changeset/` that a pull request adds, saying in one entry what it changes for a Course's maintainer and how far it bumps the version, `patch` unless its ticket says otherwise; empty when a Course would notice nothing. The next release's notes are made of them (ADR-0021). _Avoid_: release note file

**Version PR**: The pull request, on the branch `changeset-release/main`, that `version.yml` keeps open while changesets wait on `main`: it bumps the version in `package.json` and adds their entries to `CHANGELOG.md`. A person merging it is the decision to release, and the tag it brings starts the release (ADR-0021). _Avoid_: release PR

**Finished signal**: The line a review's agent ends its very last message with, once its fixes are committed and its verdict written. If the agent's process then hangs instead of exiting, the run stops it and extracts the findings from its session; an agent that goes silent without it having been the last thing printed is a broken run. _Avoid_: completion promise, done marker
