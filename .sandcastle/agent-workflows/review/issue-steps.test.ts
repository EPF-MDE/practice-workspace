import { spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { putGithubWriteOnPath } from "../shared/fake-github-write";
import { stepScript } from "../shared/step-script";
import { writeExecutable } from "../shared/test-shell";
import type { IssueToOpen } from "./issues";

const VERDICT = "## Standards: PASS\nFine.\n\n## Spec: PASS\nMet.\n";

const openTheIssues = (issues: IssueToOpen[], refused = false) => {
  const dir = mkdtempSync(join(tmpdir(), "review-issues-"));
  mkdirSync(join(dir, "tmp"));
  writeFileSync(join(dir, "calls"), "");
  writeFileSync(join(dir, "tmp/review-verdict.md"), VERDICT);
  writeFileSync(join(dir, "review-issues.json"), JSON.stringify(issues));
  writeExecutable(
    join(dir, "gh"),
    `#!/bin/bash
echo "$*" >> "${dir}/calls"
${refused ? 'echo "gh: Gone (HTTP 410)" >&2; exit 1' : ""}
cat "\${8#body=@}" >> "${dir}/bodies"
echo "https://github.com/owner/repo/issues/$((39 + $(wc -l < "${dir}/calls")))"
`
  );
  putGithubWriteOnPath(dir);
  const script = stepScript(
    "agent-review.yml",
    "review",
    "Open an issue for each finding that does not block"
  ).replaceAll("/tmp/", `${dir}/tmp/`);
  const { status } = spawnSync("bash", ["-c", script], {
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      RUNNER_TEMP: dir,
      GH_REPO: "owner/repo",
    },
  });
  const read = (file: string) => readFileSync(join(dir, file), "utf8");
  return {
    status,
    calls: read("calls").split("\n").filter(Boolean),
    verdict: read("tmp/review-verdict.md"),
    bodies: () => read("bodies"),
  };
};

describe("the findings that do not block", () => {
  it("each open an issue with no label, linked from the verdict", () => {
    const { status, calls, verdict, bodies } = openTheIssues([
      { title: 'Merge "a" & `b`', body: "First\nbody." },
      { title: "Rename c", body: "Second body." },
    ]);

    expect(status).toBe(0);
    expect(calls).toHaveLength(2);
    expect(calls.join("\n")).not.toContain("label");
    expect(bodies()).toContain("First\nbody.");
    expect(bodies()).toContain("Second body.");
    expect(verdict.startsWith(VERDICT)).toBe(true);
    expect(verdict).toContain(
      '- [Merge "a" & `b`](https://github.com/owner/repo/issues/40)'
    );
    expect(verdict).toContain(
      "- [Rename c](https://github.com/owner/repo/issues/41)"
    );
  });

  it("leave the verdict as it was when there are none", () => {
    const { status, calls, verdict } = openTheIssues([]);

    expect([status, calls, verdict]).toEqual([0, [], VERDICT]);
  });

  it("fail the run when GitHub refuses the issue", () => {
    expect(
      openTheIssues([{ title: "Rename c", body: "Body." }], true).status
    ).not.toBe(0);
  });
});
