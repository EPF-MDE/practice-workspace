import { spawnSync } from "node:child_process";
import { chmodSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { commentOn, putGithubWriteOnPath } from "../shared/fake-github-write";
import { stepScript } from "../shared/step-script";

const commentedOn7 = "repos/owner/repo/issues/7/comments";

const report = stepScript(
  "agent-update-open-prs.yml",
  "update",
  "Report on each one"
);

type Result = { number?: number; outcome: string; diff?: string };

type GitHub = {
  reviewed?: boolean;
  commentsFailOn?: number;
  statusReadFails?: boolean;
  statusWriteFails?: boolean;
};

const REVIEWED = {
  statuses: [
    { context: "check", state: "success" },
    { context: "agent-review", state: "success", description: "PASS" },
  ],
};

const NOT_REVIEWED = { statuses: [{ context: "check", state: "success" }] };

const writeResults = (file: string, results: Result[]) =>
  writeFileSync(
    file,
    results
      .map(({ number = 7, outcome, diff = "" }) =>
        JSON.stringify({
          number,
          old: `old${number}`,
          new: `new${number}`,
          outcome,
          diff,
        })
      )
      .map((line) => `${line}\n`)
      .join("")
  );

const fakeGitHub = (
  dir: string,
  {
    reviewed = true,
    commentsFailOn,
    statusReadFails = false,
    statusWriteFails = false,
  }: GitHub
) => {
  writeFileSync(join(dir, "calls"), "");
  writeFileSync(
    join(dir, "status.json"),
    JSON.stringify(reviewed ? REVIEWED : NOT_REVIEWED)
  );
  writeFileSync(
    join(dir, "gh"),
    `#!/bin/sh
echo "$*" >> "${dir}/calls"
case "$*" in
  "api repos/owner/repo/commits/"*"/status") ${statusReadFails ? "exit 1" : `cat "${dir}/status.json"`} ;;
  *--input*) ${statusWriteFails ? "exit 1" : `cat "$6" >> "${dir}/calls"`} ;;
  "${commentOn("owner/repo", commentsFailOn ?? "none")}"*) exit 1 ;;
esac
`
  );
  chmodSync(join(dir, "gh"), 0o755);
  putGithubWriteOnPath(dir);
};

const reportOn = (results: Result[], gitHub: GitHub = {}) => {
  const dir = mkdtempSync(join(tmpdir(), "update-report-"));
  const resultsFile = join(dir, "results.jsonl");
  writeResults(resultsFile, results);
  fakeGitHub(dir, gitHub);
  const summaryFile = join(dir, "summary.md");
  writeFileSync(summaryFile, "");
  const run = spawnSync("bash", ["-c", report], {
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      GH_REPO: "owner/repo",
      RESULTS: resultsFile,
      BASE: "abc123",
      RUN_URL: "https://example.com/run",
      GITHUB_STEP_SUMMARY: summaryFile,
    },
  });
  expect(run.stderr).toBe("");
  expect(run.status).toBe(0);
  return {
    calls: readFileSync(join(dir, "calls"), "utf8"),
    summary: readFileSync(summaryFile, "utf8"),
  };
};

const OUTCOMES: Result[] = [
  { outcome: "updated", diff: "unchanged" },
  { outcome: "updated", diff: "changed" },
  { outcome: "conflicts" },
  { outcome: "stopped" },
  { outcome: "moved" },
  { outcome: "up-to-date" },
  { outcome: "superseded" },
  { outcome: "reviewed" },
];

describe("a pull request whose diff is unchanged", () => {
  it("carries the review over, and says nothing", () => {
    const { calls } = reportOn([{ outcome: "updated", diff: "unchanged" }]);

    expect(calls).toContain("api --method POST repos/owner/repo/statuses/new7");
    expect(calls).toContain(
      '{"state":"success","context":"agent-review","description":"PASS"}'
    );
    expect(calls).not.toContain("/comments");
  });

  it("carries nothing, and comments, when the old head had no review", () => {
    const { calls } = reportOn([{ outcome: "updated", diff: "unchanged" }], {
      reviewed: false,
    });

    expect(calls).not.toContain("statuses/new7");
    expect(calls).toContain(commentedOn7);
  });

  it.each([
    ["its statuses cannot be read", { statusReadFails: true }],
    ["its status cannot be written", { statusWriteFails: true }],
  ])("comments when %s", (_, gitHub) => {
    const { calls } = reportOn(
      [{ outcome: "updated", diff: "unchanged" }],
      gitHub
    );

    expect(calls).toContain(commentedOn7);
  });
});

describe("reporting on each pull request", () => {
  it("carries nothing, adds no label, and comments, when the diff changed", () => {
    const { calls } = reportOn([{ outcome: "updated", diff: "changed" }]);

    expect(calls).not.toContain("statuses/new7");
    expect(calls).not.toContain("--add-label");
    expect(calls).toContain(commentedOn7);
  });

  it.each(["moved", "superseded", "stopped"])(
    "comments on one that %s",
    (outcome) => {
      expect(reportOn([{ outcome }]).calls).toContain(commentedOn7);
    }
  );

  it.each(["up-to-date", "conflicts", "reviewed"])(
    "says nothing when %s",
    (outcome) => {
      expect(reportOn([{ outcome }]).calls).toBe("");
    }
  );

  it("carries the next one's review over when a comment fails", () => {
    const { calls } = reportOn(
      [
        { number: 7, outcome: "updated", diff: "changed" },
        { number: 8, outcome: "updated", diff: "unchanged" },
      ],
      { commentsFailOn: 7 }
    );

    expect(calls).toContain("api --method POST repos/owner/repo/statuses/new8");
  });
});

describe("the job summary", () => {
  it("writes one line per pull request to the job summary", () => {
    const { summary } = reportOn(
      OUTCOMES.map((result, index) => ({ ...result, number: index + 1 }))
    );

    const lines = summary.split("\n").filter((line) => line.includes("#"));
    expect(lines).toHaveLength(OUTCOMES.length);
    OUTCOMES.forEach((_, index) =>
      expect(
        lines.filter((line) => line.includes(`#${index + 1}`))
      ).toHaveLength(1)
    );
  });
});
