import { spawnSync } from "node:child_process";
import { chmodSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { stepScript } from "../shared/step-script";

const step = (name: string) => stepScript("agent-review.yml", "review", name);

type Run = {
  stepName: string;
  command: string;
  fake: string;
  env?: Record<string, string>;
};

const runWithA = ({ stepName, command, fake, env = {} }: Run) => {
  const dir = mkdtempSync(join(tmpdir(), "after-the-review-"));
  writeFileSync(join(dir, "calls"), "");
  writeFileSync(join(dir, "output"), "");
  writeFileSync(
    join(dir, command),
    `#!/bin/bash
echo "${command} $*" >> "${dir}/calls"
${fake}
`
  );
  chmodSync(join(dir, command), 0o755);
  const result = spawnSync("bash", ["-e", "-c", step(stepName)], {
    cwd: dir,
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      GITHUB_OUTPUT: join(dir, "output"),
      PR_NUMBER: "7",
      ...env,
    },
  });
  return {
    status: result.status,
    calls: readFileSync(join(dir, "calls"), "utf8").split("\n").filter(Boolean),
    output: readFileSync(join(dir, "output"), "utf8").trim(),
  };
};

describe("the review run's Run check step", () => {
  const runCheck = (docsOnly: string, npmExits: number) =>
    runWithA({
      stepName: "Run check",
      command: "npm",
      fake: `exit ${npmExits}`,
      env: { DOCS_ONLY: docsOnly },
    });

  it("runs npm run check on a diff that touches code", () => {
    expect(runCheck("false", 0)).toMatchObject({
      status: 0,
      calls: ["npm run check"],
    });
  });

  it("fails when npm run check fails", () => {
    expect(runCheck("false", 1).status).not.toBe(0);
  });

  it("passes without running npm run check on a docs-only diff", () => {
    expect(runCheck("true", 1)).toMatchObject({ status: 0, calls: [] });
  });
});

describe("the review run's look at whether the pull request is still open", () => {
  const whenGh = (fake: string) =>
    runWithA({
      stepName: "Find whether the pull request is still open",
      command: "gh",
      fake,
    }).output;

  it.each([
    ["OPEN", "closed=false"],
    ["MERGED", "closed=true"],
    ["CLOSED", "closed=true"],
  ])("reads %s as %s", (state, output) => {
    expect(whenGh(`echo ${state}`)).toBe(output);
  });

  it("ends as if it were open when GitHub does not answer", () => {
    expect(whenGh("exit 1")).toBe("closed=false");
  });
});
