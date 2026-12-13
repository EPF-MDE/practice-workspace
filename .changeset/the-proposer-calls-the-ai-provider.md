---
"practice-workspace": patch
---

The Eval's answers get their proposals from the AI provider the Instance settings name, in batches, at most one call every minimum interval and up to the token budget per call. A follow-up's answer is now read against the wording the Student was shown.

**For a Course:** three new Instance settings, `WORKSPACE_AI_PROVIDER_URL` (the provider's OpenAI-compatible address, such as `https://…/v1`), `WORKSPACE_AI_PROVIDER_MODEL` and `WORKSPACE_AI_PROVIDER_KEY`. Set all three, or none: with some only, the Instance refuses to start and names the missing one; with none, it proposes nothing and the answers wait. Before the Course's first Eval, run `uv run python -m app try-the-ai-provider ANSWERS.json` in `backend/` with fictional answers, and set `WORKSPACE_PROPOSER_MINIMUM_INTERVAL_SECONDS` and `WORKSPACE_PROPOSER_TOKEN_BUDGET_PER_CALL` from the delays it prints and the provider's published limits.
