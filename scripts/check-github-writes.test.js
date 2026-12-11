import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { checkOn } from "./repository-with.js";

const script = join(import.meta.dirname, "check-github-writes.js");

const workflow = (run) => `on: workflow_dispatch
jobs:
  work:
    runs-on: ubuntu-latest
    steps:
      - name: Write
        run: |
          # A comment may name gh pr edit.
${run}
`;

const check = (run) =>
  checkOn("node", script, { ".github/workflows/agent.yml": workflow(run) });

describe("check-github-writes", () => {
  it("passes a workflow that writes through github-write", () => {
    const result =
      check(`          github-write label "$PR_NUMBER" --add agent:blocked
          github-write comment "$PR_NUMBER" --body-file /tmp/verdict.md
          gh pr view "$PR_NUMBER" --json labels`);

    expect(result.stderr).toBe("");
    expect(result.status).toBe(0);
  });

  it.each([
    'gh pr edit "$PR_NUMBER" --add-label agent:blocked || true',
    'gh pr comment "$PR_NUMBER" --body-file /tmp/verdict.md',
    'gh issue edit "$n" --remove-label agent:in-progress',
    'gh issue comment "$n" --body "Done."',
    'gh pr review "$PR_NUMBER" --comment --body "Done."',
  ])("refuses %s, naming its file and line", (line) => {
    const result = check(`          echo first
          ${line}`);

    expect(result.stderr).toContain(`.github/workflows/agent.yml:10: ${line}`);
    expect(result.status).toBe(1);
  });
});
