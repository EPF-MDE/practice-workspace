# The Software Factory's agent runs on a Claude subscription, with its secrets on its step only, and no workflow gives a fork's code the secrets

Every Software Factory workflow runs one agent, `claudeAgent` in `.sandcastle/agent-workflows/shared/common.ts`. Its workflows hold secrets the agent needs (`CLAUDE_CODE_OAUTH_TOKEN`, and `POSTHOG_API_KEY` for the factory's own PostHog), and the Engine is public, so anyone can open a pull request from a fork. **So the agent authenticates with a Claude subscription, through `CLAUDE_CODE_OAUTH_TOKEN`, and runs with its permission checks skipped, as Sandcastle runs every agent, so it can use any tool. What keeps it in bounds is the workflow around it, which `npm run check` guards: it refuses a workflow that hands an agent-only secret to a step that does not run the agent, or hands any step every secret at once (`scripts/check-agent-secrets.js`), and it refuses any workflow triggered by `workflow_run`, and any `pull_request_target` workflow that could run code of the pull request (`scripts/check-workflow-triggers.js`).**

- **The agent's step is the one whose `run` calls a script in `.sandcastle/agent-workflows/`.** An agent-only secret set in a workflow's or a job's `env`, or in any other step's, fails the check; so does `toJSON(secrets)` anywhere.
- **`pull_request_target` and `workflow_run` run in the base repository's context**, with its secrets and a write token, even for a fork's code. On `pull_request`, GitHub gives a fork's pull request neither: it runs with a read-only token and no secret.
- **No agent job declares `cache-mode: write`.** Since June 2026 GitHub gives a job started by an event a stranger can start a read-only cache token for `main`'s scope; a job could ask for write anyway. But it runs an agent on text a stranger wrote, and whatever it saved would be restored by every later run on `main`, the ones holding `FACTORY_PAT` included. So the agents only read the caches, and `warm-caches.yml`, which runs no agent and holds no secret, alone writes them.
- **These come from the factory's spec**, issue #503 of the repository the Engine was first built in (story 36 and "Added on top: PostHog"), and from issue #509 of that same repository.

## A `pull_request_target` workflow runs only `gh`

GitHub runs no `pull_request` workflow on a pull request that conflicts with its base, so a factory label on one started nothing, and nothing said so. `pull_request_target` runs even then, but in the base repository's context, with its secrets, whoever opened the pull request. **So a workflow may run on `pull_request_target` only if no code of the pull request can run in it: it checks out nothing, uses no action, calls no `git`, interpolates no `${{ }}` expression in a script, and every job skips a fork's pull request. `scripts/check-workflow-triggers.js` refuses one that breaks any of these.** `agent-answer-labels.yml` is the one such workflow.

- **No expression in a script**, because a pull request's title, body or branch name interpolated into `run` is a script injection. The workflow reads what it needs through `env`.
- **A fork's pull request is skipped** even though only a collaborator can label one: the label is no reason to give a stranger's pull request a step holding the factory's token.
- **Waiting for the nightly rebase, or a scheduled survey of the labels,** were the alternatives. Both left a label unanswered for hours.

## Considered options

- **Bill the API with `ANTHROPIC_API_KEY`.** Possible at any time: pass `ANTHROPIC_API_KEY` in `claudeAgent` and in the workflow's env in place of `CLAUDE_CODE_OAUTH_TOKEN`.
- **`permissionMode: "auto"`, AI-mediated approvals.** Claude Code accepts it, and Sandcastle then passes it in place of skipping the checks, but only Claude offers it; other agents do not.
