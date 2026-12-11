import { describe, expect, it } from "vitest";
import { everyJob } from "./step-script";

const FETCH = "Fetch github-write";

const writingJobs = everyJob().filter(({ steps }) =>
  steps.some(
    ({ name, run }) => name !== FETCH && /\bgithub-write\s/.test(run ?? "")
  )
);

describe("every job that writes to GitHub fetches github-write first", () => {
  it("finds the jobs that write", () => {
    expect(writingJobs.length).toBeGreaterThanOrEqual(12);
  });

  it.each(writingJobs)("$where fetches it in its first step", ({ steps }) => {
    expect(steps[0]?.name).toBe(FETCH);
    expect(steps[0]?.run).toContain(
      ".sandcastle/agent-workflows/shared/github-write.sh?ref=$GITHUB_WORKFLOW_SHA"
    );
  });
});
