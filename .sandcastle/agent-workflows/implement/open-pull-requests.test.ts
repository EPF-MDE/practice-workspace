import { spawnSync } from "node:child_process";
import {
  chmodSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { parse } from "yaml";
import { describeWhereBashRunsTheStep } from "../shared/bash-version";
import { stepScript } from "../shared/step-script";

const WORKFLOW = "agent-implement.yml";
const JOB = "open-pull-requests";
const find = stepScript(
  WORKFLOW,
  JOB,
  "Find the open pull requests that build this ticket"
);
const refuse = stepScript(WORKFLOW, JOB, "Refuse the ticket");
const reportFailedLookup = stepScript(WORKFLOW, JOB, "Report a failed lookup");

type OpenPullRequest = {
  number: number;
  headRefName: string;
  closingIssuesReferences: { number: number }[];
};

const open = (
  number: number,
  headRefName: string,
  closes: number[] = []
): OpenPullRequest => ({
  number,
  headRefName,
  closingIssuesReferences: closes.map((each) => ({ number: each })),
});

const executable = (path: string, content: string) => {
  writeFileSync(path, content);
  chmodSync(path, 0o755);
};

const workspace = () => {
  const dir = mkdtempSync(join(tmpdir(), "open-prs-"));
  mkdirSync(join(dir, "tmp"));
  for (const empty of ["calls", "output"]) writeFileSync(join(dir, empty), "");
  return dir;
};

const runStep = (dir: string, script: string, env: Record<string, string>) =>
  spawnSync("bash", ["-c", script.replaceAll("/tmp/", `${dir}/tmp/`)], {
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      GITHUB_OUTPUT: join(dir, "output"),
      GH_REPO: "R",
      RUN_URL: "https://run",
      ISSUE_NUMBER: "2",
      ...env,
    },
  });

const pullRequestsFound = (openPullRequests: OpenPullRequest[]) => {
  const dir = workspace();
  writeFileSync(join(dir, "open.json"), JSON.stringify(openPullRequests));
  executable(
    join(dir, "gh"),
    `#!/bin/bash
echo "gh $*" >> "${dir}/calls"
case "$*" in
  "pr list --state open --limit 1000 --json number,headRefName,closingIssuesReferences") cat "${dir}/open.json" ;;
  *) echo "unexpected gh $*" >&2; exit 1 ;;
esac
`
  );
  const result = runStep(dir, find, {});
  expect(result.stderr).toBe("");
  expect(result.status).toBe(0);
  return readFileSync(join(dir, "output"), "utf8");
};

describeWhereBashRunsTheStep("finding the open pull requests", () => {
  it("finds one on the implementer's branch for the ticket", () => {
    expect(pullRequestsFound([open(203, "agent/issue-2-48772346261")])).toBe(
      "numbers=#203\n"
    );
  });

  it("finds one on another branch that closes the ticket", () => {
    expect(pullRequestsFound([open(7, "fix-the-thing", [5, 2])])).toBe(
      "numbers=#7\n"
    );
  });

  it("names every pull request that builds the ticket", () => {
    expect(
      pullRequestsFound([
        open(210, "agent/issue-2-9"),
        open(8, "elsewhere"),
        open(203, "agent/issue-2-1", [2]),
        open(9, "by-hand", [2]),
      ])
    ).toBe("numbers=#9 #203 #210\n");
  });

  it.each<[string, OpenPullRequest[]]>([
    ["no open pull request", []],
    ["another ticket's branch", [open(4, "agent/issue-21-1")]],
    ["another ticket's closing reference", [open(4, "fix", [21])]],
    ["a branch that only mentions the ticket", [open(4, "x/agent/issue-2-1")]],
  ])("finds none with %s", (_, openPullRequests) => {
    expect(pullRequestsFound(openPullRequests)).toBe("numbers=\n");
  });
});

const githubWrites = (script: string, env: Record<string, string> = {}) => {
  const dir = workspace();
  executable(
    join(dir, "github-write"),
    `#!/bin/bash
if [ "$1" = comment ]; then echo "comment $2 $4" >> "${dir}/calls"; else echo "$*" >> "${dir}/calls"; fi
`
  );
  const result = runStep(dir, script, env);
  expect(result.stderr).toBe("");
  expect(result.status).toBe(0);
  return readFileSync(join(dir, "calls"), "utf8").split("\n").filter(Boolean);
};

const refusal = (numbers: string) => githubWrites(refuse, { NUMBERS: numbers });

describeWhereBashRunsTheStep("refusing the ticket", () => {
  it("takes the trigger and any block off the ticket", () => {
    expect(refusal("#203")[0]).toBe(
      "label 2 --remove agent:implement --remove agent:blocked"
    );
  });

  it("names the open pull request on the ticket, as a status line", () => {
    const comment = refusal("#203")[1];

    expect(comment).toMatch(/^comment 2 /);
    expect(comment).toContain("#203");
    expect(comment).toContain("<!-- factory:status -->");
  });

  it("names each open pull request when there are several", () => {
    const comment = refusal("#9 #203 #210")[1];

    for (const each of ["#9", "#203", "#210"]) expect(comment).toContain(each);
  });
});

describeWhereBashRunsTheStep("a lookup that failed", () => {
  it("blocks the ticket and says to retry, as a status line", () => {
    const [label, comment] = githubWrites(reportFailedLookup);

    expect(label).toBe("label 2 --remove agent:implement --add agent:blocked");
    expect(comment).toMatch(/^comment 2 /);
    expect(comment).toContain("Re-add `agent:implement` to retry");
    expect(comment).toContain("<!-- factory:status -->");
  });
});

type Job = {
  needs?: string | string[];
  if?: string;
  steps: { name: string; run?: string; uses?: string }[];
};

const jobs = parse(
  readFileSync(
    join(import.meta.dirname, "../../../.github/workflows", WORKFLOW),
    "utf8"
  )
).jobs as Record<string, Job>;

describe("the implement job", () => {
  it("runs after the lookup, and only when it found no open pull request", () => {
    expect(jobs.implement?.needs).toBe(JOB);
    expect(jobs.implement?.if).toContain(`needs.${JOB}.outputs.numbers == ''`);
  });

  it("leaves the lookup job nothing to install and no agent slot to wait for", () => {
    const steps = jobs[JOB]?.steps ?? [];

    expect(steps.length).toBeGreaterThan(0);
    for (const { uses, run = "" } of steps) {
      expect(uses).toBeUndefined();
      expect(run).not.toMatch(/\bnpm\b|\bnpx\b|\buv\b|install|agent-slot/);
    }
  });
});
