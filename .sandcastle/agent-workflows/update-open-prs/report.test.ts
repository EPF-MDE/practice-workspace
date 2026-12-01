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

type Result = { outcome: string; diff?: string };

const reportOn = ({ outcome, diff = "" }: Result) => {
  const dir = mkdtempSync(join(tmpdir(), "update-report-"));
  const results = join(dir, "results.jsonl");
  writeFileSync(
    results,
    `${JSON.stringify({ number: 7, old: "old", new: "new", outcome, diff })}\n`
  );
  writeFileSync(join(dir, "calls"), "");
  writeFileSync(
    join(dir, "status.json"),
    JSON.stringify({
      statuses: [
        { context: "check", state: "success" },
        { context: "agent-review", state: "success", description: "PASS" },
      ],
    })
  );
  writeFileSync(
    join(dir, "gh"),
    `#!/bin/sh
echo "$*" >> "${dir}/calls"
case "$*" in
  "api repos/owner/repo/commits/old/status") cat "${dir}/status.json" ;;
  *--input*) cat "$6" >> "${dir}/calls" ;;
esac
`
  );
  chmodSync(join(dir, "gh"), 0o755);
  const run = spawnSync("bash", ["-c", report], {
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      GH_REPO: "owner/repo",
      RESULTS: results,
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
    const calls = reportOn({ outcome: "updated", diff: "unchanged" });

    expect(calls).toContain("api --method POST repos/owner/repo/statuses/new");
    expect(calls).toContain(
      '{"state":"success","context":"agent-review","description":"PASS"}'
    );
    expect(calls).toContain("its review stands");
  });

  it("asks for a review, and adds no label, when the diff changed", () => {
    const calls = reportOn({ outcome: "updated", diff: "changed" });

    expect(calls).not.toContain("statuses/new");
    expect(calls).not.toContain("--add-label");
    expect(calls).toContain("add `agent:review` once an agent slot is free");
  });

  it("says why one that conflicts was skipped", () => {
    expect(reportOn({ outcome: "conflicts" })).toContain(
      "pr comment 7 --body Not brought onto `main`: it conflicts"
    );
  });

  it.each(["up-to-date", "superseded"])("says nothing when %s", (outcome) => {
    expect(reportOn({ outcome })).toBe("");
  });
});
