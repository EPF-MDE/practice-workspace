import { spawnSync } from "node:child_process";
import { chmodSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { stepScript } from "../shared/step-script";

const report = stepScript(
  "agent-update-open-prs.yml",
  "update",
  "Report on each one"
);

type Result = { number?: number; outcome: string; diff?: string };

type GitHub = { reviewed?: boolean; commentsFailOn?: number };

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
  { reviewed = true, commentsFailOn }: GitHub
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
  "api repos/owner/repo/commits/"*"/status") cat "${dir}/status.json" ;;
  *--input*) cat "$6" >> "${dir}/calls" ;;
  "pr comment ${commentsFailOn ?? "none"} "*) exit 1 ;;
esac
`
  );
  chmodSync(join(dir, "gh"), 0o755);
};

const reportOn = (results: Result[], gitHub: GitHub = {}) => {
  const dir = mkdtempSync(join(tmpdir(), "update-report-"));
  const resultsFile = join(dir, "results.jsonl");
  writeResults(resultsFile, results);
  fakeGitHub(dir, gitHub);
  const run = spawnSync("bash", ["-c", report], {
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      GH_REPO: "owner/repo",
      RESULTS: resultsFile,
      BASE: "abc123",
      RUN_URL: "https://example.com/run",
    },
  });
  expect(run.stderr).toBe("");
  expect(run.status).toBe(0);
  return readFileSync(join(dir, "calls"), "utf8");
};

describe("reporting on each pull request", () => {
  it("carries the review over to the new head when the diff is unchanged", () => {
    const calls = reportOn([{ outcome: "updated", diff: "unchanged" }]);

    expect(calls).toContain("api --method POST repos/owner/repo/statuses/new7");
    expect(calls).toContain(
      '{"state":"success","context":"agent-review","description":"PASS"}'
    );
    expect(calls).toContain("pr comment 7");
  });

  it("carries nothing, and still comments, when the old head had no review", () => {
    const calls = reportOn([{ outcome: "updated", diff: "unchanged" }], {
      reviewed: false,
    });

    expect(calls).not.toContain("statuses/new7");
    expect(calls).toContain("pr comment 7");
  });

  it("carries nothing, and adds no label, when the diff changed", () => {
    const calls = reportOn([{ outcome: "updated", diff: "changed" }]);

    expect(calls).not.toContain("statuses/new7");
    expect(calls).not.toContain("--add-label");
    expect(calls).toContain("pr comment 7");
  });

  it.each(["conflicts", "moved"])("comments on one that %s", (outcome) => {
    expect(reportOn([{ outcome }])).toContain("pr comment 7");
  });

  it.each(["up-to-date", "superseded"])("says nothing when %s", (outcome) => {
    expect(reportOn([{ outcome }])).toBe("");
  });

  it("carries the next one's review over when a comment fails", () => {
    const calls = reportOn(
      [
        { number: 7, outcome: "updated", diff: "changed" },
        { number: 8, outcome: "updated", diff: "unchanged" },
      ],
      { commentsFailOn: 7 }
    );

    expect(calls).toContain("api --method POST repos/owner/repo/statuses/new8");
  });
});
