import { spawnSync } from "node:child_process";
import { chmodSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { stepScript } from "../shared/step-script";

const whetherClosed = (gh: string): string => {
  const dir = mkdtempSync(join(tmpdir(), "review-open-"));
  writeFileSync(join(dir, "gh"), `#!/bin/bash\n${gh}\n`);
  chmodSync(join(dir, "gh"), 0o755);
  const output = join(dir, "output");
  writeFileSync(output, "");
  const result = spawnSync(
    "bash",
    [
      "-e",
      "-c",
      stepScript(
        "agent-review.yml",
        "review",
        "Find whether the pull request is still open"
      ),
    ],
    {
      env: {
        ...process.env,
        PATH: `${dir}:${process.env.PATH}`,
        GITHUB_OUTPUT: output,
        PR_NUMBER: "7",
      },
    }
  );
  expect(result.status).toBe(0);
  return readFileSync(output, "utf8").trim();
};

describe("whether the reviewed pull request is closed", () => {
  it("is not closed while it is open", () => {
    expect(whetherClosed("echo OPEN")).toBe("closed=false");
  });

  it.each(["MERGED", "CLOSED"])("is closed once %s", (state) => {
    expect(whetherClosed(`echo ${state}`)).toBe("closed=true");
  });

  it("is not closed when GitHub does not answer", () => {
    expect(whetherClosed("exit 1")).toBe("closed=false");
  });
});
