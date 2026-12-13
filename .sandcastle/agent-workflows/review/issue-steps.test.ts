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

const openTheIssues = (
  issues: IssueToOpen[] | "missing" | "empty",
  refused = "none"
) => {
  const dir = mkdtempSync(join(tmpdir(), "review-issues-"));
  mkdirSync(join(dir, "tmp"));
  writeFileSync(join(dir, "calls"), "");
  writeFileSync(join(dir, "tmp/review-verdict.md"), VERDICT);
  if (issues !== "missing") {
    writeFileSync(
      join(dir, "review-issues.json"),
      issues === "empty" ? "" : JSON.stringify(issues)
    );
  }
  writeExecutable(
    join(dir, "gh"),
    `#!/bin/bash
echo "$*" >> "${dir}/calls"
case "$*" in *"${refused}"*) echo "gh: Gone (HTTP 410)" >&2; exit 1 ;; esac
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
  const { status, stdout } = spawnSync("bash", ["-c", script], {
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
    stdout,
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

  it.each(["missing", "empty"] as const)(
    "stop nothing when their file is %s, as on a branch from before it",
    (file) => {
      const { status, calls, verdict } = openTheIssues(file);

      expect([status, calls, verdict]).toEqual([0, [], VERDICT]);
    }
  );

  it("go whole in the verdict when GitHub refuses their issue, and the run goes on", () => {
    const { status, stdout, verdict } = openTheIssues(
      [
        { title: "Rename c", body: "First line.\n\nSecond line." },
        { title: "Merge d", body: "Another body." },
      ],
      "Rename c"
    );

    expect(status).toBe(0);
    expect(stdout).toContain("::warning::");
    expect(verdict).toContain(
      "- **Rename c**, whose issue GitHub refused:\n\n  First line.\n\n  Second line.\n"
    );
    expect(verdict).toContain("- [Merge d](https://github.com/");
    expect(verdict).not.toContain("Another body.");
  });
});
