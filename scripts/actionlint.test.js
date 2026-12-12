import { spawnSync } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, join } from "node:path";
import { describe, expect, it } from "vitest";

const script = join(import.meta.dirname, "actionlint.js");
const expression =
  "${{ format('{0} on #{1}', github.event_name, github.event.issue.number) }}";
const silentShellcheckFirstOnPath = () => {
  const folder = mkdtempSync(join(tmpdir(), "shellcheck-"));
  writeFileSync(join(folder, "shellcheck"), "#!/bin/sh\necho '[]'\n", {
    mode: 0o755,
  });
  return `${folder}${delimiter}${process.env.PATH}`;
};
const longEnoughForAColdDownload = { timeout: 60_000 };

const lintWorkflow = (runName, run = 'echo "$GITHUB_EVENT_NAME"', env = {}) => {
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
      - run: ${run}
`
  );
  return spawnSync(process.execPath, [script, "-no-color", file], {
    encoding: "utf8",
    env: { ...process.env, ...env },
  });
};

describe("actionlint", longEnoughForAColdDownload, () => {
  it("passes a run-name whose expression is quoted", () => {
    const result = lintWorkflow(`"${expression}"`);

    expect(result.stdout).toBe("");
    expect(result.status).toBe(0);
  });

  it("refuses a plain-scalar run-name that a ' #' cuts short, as in #208", () => {
    const result = lintWorkflow(expression);

    expect(result.stdout).toContain("agent.yml:2:");
    expect(result.status).toBe(1);
  });

  it("lints a run: block with its own shellcheck, whatever the PATH holds", () => {
    const result = lintWorkflow(`"${expression}"`, "echo $GITHUB_EVENT_NAME", {
      PATH: silentShellcheckFirstOnPath(),
    });

    expect(result.stdout).toContain("SC2086");
    expect(result.status).toBe(1);
  });
});
