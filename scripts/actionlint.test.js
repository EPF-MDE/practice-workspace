import { spawnSync } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const script = join(import.meta.dirname, "actionlint.js");
const longEnoughForAColdDownload = { timeout: 60_000 };

const lintWorkflow = (runName) => {
  const file = join(mkdtempSync(join(tmpdir(), "actionlint-")), "agent.yml");
  writeFileSync(
    file,
    `name: Agent
run-name: ${runName}
on:
  issues:
    types: [labeled]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: echo "$GITHUB_EVENT_NAME"
`
  );
  return spawnSync("node", [script, "-no-color", file], { encoding: "utf8" });
};

describe("actionlint", longEnoughForAColdDownload, () => {
  it("passes a run-name whose expression is quoted", () => {
    const result = lintWorkflow(
      `"\${{ format('{0} on #{1}', github.event_name, github.event.issue.number) }}"`
    );

    expect(result.stdout).toBe("");
    expect(result.status).toBe(0);
  });

  it("refuses a plain-scalar run-name that a ' #' cuts short, as in #208", () => {
    const result = lintWorkflow(
      `\${{ format('{0} on #{1}', github.event_name, github.event.issue.number) }}`
    );

    expect(result.stdout).toContain("agent.yml:2:");
    expect(result.status).toBe(1);
  });
});
