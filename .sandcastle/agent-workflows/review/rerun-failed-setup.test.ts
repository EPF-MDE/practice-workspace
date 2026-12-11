import { spawnSync } from "node:child_process";
import { chmodSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, it } from "vitest";
import { describeWhereBashRunsTheStep } from "../shared/bash-version";
import { stepScript } from "../shared/step-script";

const decide = stepScript(
  "agent-rerun-failed-setup.yml",
  "rerun",
  "Find whether the run failed in setup, before any agent"
);

type Run = {
  status?: string;
  path?: string;
  event?: string;
  conclusion?: string | null;
  attempt?: number;
  pr?: number | null;
  slot?: string;
  failedStep?: string | null;
  prState?: string;
};

const SETUP_FAILED: Required<Run> = {
  status: "completed",
  path: ".github/workflows/agent-review.yml",
  event: "pull_request",
  conclusion: "failure",
  attempt: 1,
  pr: 7,
  slot: "skipped",
  failedStep: "Install Playwright's Chromium",
  prState: "OPEN",
};

const fakeGitHub = (dir: string, run: Required<Run>) => {
  writeFileSync(
    join(dir, "run.json"),
    JSON.stringify({
      status: run.status,
      path: run.path,
      event: run.event,
      conclusion: run.conclusion,
      run_attempt: run.attempt,
      pull_requests: run.pr === null ? [] : [{ number: run.pr }],
    })
  );
  const steps = [
    { name: "Transition labels", conclusion: "success" },
    ...(run.failedStep === null
      ? []
      : [{ name: run.failedStep, conclusion: "failure" }]),
    { name: "Wait for an agent slot", conclusion: run.slot },
    { name: "Review the pull request", conclusion: run.slot },
  ];
  writeFileSync(
    join(dir, "jobs.json"),
    JSON.stringify({ jobs: [{ name: "review", steps }] })
  );
  writeFileSync(join(dir, "calls"), "");
  writeFileSync(
    join(dir, "gh"),
    `#!/bin/bash
echo "GH_TOKEN=$GH_TOKEN gh $*" >> "${dir}/calls"
case "$*" in
  "api repos/R/actions/runs/9") cat "${dir}/run.json" ;;
  "api --paginate repos/R/actions/runs/9/attempts/1/jobs --jq "*)
    jq "\${@: -1}" "${dir}/jobs.json" ;;
  "pr view 7 --json state --jq .state") echo "${run.prState}" ;;
  *) echo "unexpected gh $*" >&2; exit 1 ;;
esac
`
  );
  chmodSync(join(dir, "gh"), 0o755);
};

const decideOn = (changes: Run) => {
  const dir = mkdtempSync(join(tmpdir(), "rerun-decide-"));
  fakeGitHub(dir, { ...SETUP_FAILED, ...changes });
  const output = join(dir, "output");
  writeFileSync(output, "");
  const result = spawnSync("bash", ["-c", decide], {
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      GH_REPO: "R",
      RUN_ID: "9",
      GH_TOKEN: "the-github-token",
      PR_TOKEN: "the-factory-pat",
      GITHUB_OUTPUT: output,
      POLL_TRIES: "3",
      POLL_SECONDS: "0",
    },
  });
  expect(result.stderr).toBe("");
  expect(result.status).toBe(0);
  return {
    output: readFileSync(output, "utf8"),
    calls: readFileSync(join(dir, "calls"), "utf8"),
  };
};

describeWhereBashRunsTheStep("re-running a review run", () => {
  it("re-runs a first attempt whose setup failed before the slot", () => {
    const { output, calls } = decideOn({});

    expect(output).toContain("rerun=true");
    expect(output).toContain("pr=7");
    expect(output).toContain("failed=Install Playwright's Chromium");
    expect(calls).toContain(
      "GH_TOKEN=the-factory-pat gh pr view 7 --json state"
    );
  });

  it.each<[string, Run]>([
    ["a second attempt", { attempt: 2 }],
    ["a run in which the agent ran", { slot: "success", failedStep: null }],
    ["a run whose slot timed out", { slot: "failure", failedStep: null }],
    ["a run that only skipped the slot", { failedStep: null }],
    ["a cancelled run", { conclusion: "cancelled" }],
    ["a successful run", { conclusion: "success" }],
    ["a run of another workflow", { path: ".github/workflows/check.yml" }],
    ["a run on another event", { event: "merge_group" }],
    ["a run with no pull request", { pr: null }],
    ["a run whose pull request is closed", { prState: "MERGED" }],
    ["a run still in progress", { status: "in_progress", conclusion: null }],
  ])("does not re-run %s", (_, changes) => {
    expect(decideOn(changes).output).toBe("rerun=false\n");
  });

  it("waits for the run to complete before it decides", () => {
    const { calls } = decideOn({ status: "in_progress", conclusion: null });

    expect(calls.match(/gh api repos\/R\/actions\/runs\/9$/gm)).toHaveLength(3);
  });
});

describeWhereBashRunsTheStep("saying so on the pull request", () => {
  it("marks the comment, so a relaunch leaves the re-run alone", () => {
    const dir = mkdtempSync(join(tmpdir(), "rerun-say-"));
    writeFileSync(
      join(dir, "github-write"),
      `#!/bin/bash\ncp "$4" "${dir}/comment"\n`
    );
    chmodSync(join(dir, "github-write"), 0o755);
    const say = stepScript(
      "agent-rerun-failed-setup.yml",
      "rerun",
      "Say so on the pull request"
    ).replaceAll("/tmp/", `${dir}/`);
    const result = spawnSync("bash", ["-c", say], {
      encoding: "utf8",
      env: {
        ...process.env,
        PATH: `${dir}:${process.env.PATH}`,
        GH_REPO: "R",
        RUN_ID: "9",
        PR_NUMBER: "7",
        FAILED: "Install dependencies",
      },
    });

    expect(result.status).toBe(0);
    expect(readFileSync(join(dir, "comment"), "utf8")).toMatch(
      /^<!-- factory:rerun-setup 9 -->\n/
    );
  });
});

describeWhereBashRunsTheStep("reading agent-review.yml's run", () => {
  it("names the step and the job agent-review.yml has", () => {
    expect(decide).toContain('select(.name == "review")');
    expect(decide).toContain('select(.name == "Wait for an agent slot")');
    expect(() =>
      stepScript("agent-review.yml", "review", "Wait for an agent slot")
    ).not.toThrow();
  });
});
