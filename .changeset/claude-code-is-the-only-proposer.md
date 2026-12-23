---
"practice-workspace": patch
---

Claude Code on the Instructor's machine is now the only Proposer of a real Instance. The AI provider, which the Instance called itself, is removed, with its settings, the minimum interval between two calls and the `try-the-ai-provider` command. `WORKSPACE_PROPOSER` on `auto` now means Claude Code when `WORKSPACE_PROPOSALS_KEY` is set, the fake with fake sign-in and no key, and nothing otherwise.

**For a Course:** without the key, a real Instance proposes no level.

- Remove `WORKSPACE_AI_PROVIDER_URL`, `WORKSPACE_AI_PROVIDER_MODEL`, `WORKSPACE_AI_PROVIDER_KEY` and `WORKSPACE_PROPOSER_MINIMUM_INTERVAL_SECONDS` from the Instance's settings. An Instance that still has them starts and ignores them.
- Set `WORKSPACE_PROPOSALS_KEY`, one long random value per Instance.
- During the Eval, run `uv run python -m app propose-levels https://<the Instance's address>` on the Instructor's machine, with the same key.
- If the `rules` of your `eval.toml` speak of an AI provider, take that line out: it is no longer true.
