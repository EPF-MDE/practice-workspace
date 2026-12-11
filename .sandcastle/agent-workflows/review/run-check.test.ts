import { spawnSync } from "node:child_process";
import { chmodSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { stepScript } from "../shared/step-script";

const runCheck = (docsOnly: string, npmExits: number) => {
  const dir = mkdtempSync(join(tmpdir(), "run-check-"));
  writeFileSync(join(dir, "calls"), "");
  writeFileSync(
    join(dir, "npm"),
    `#!/bin/bash\necho "npm $*" >> "${dir}/calls"\nexit ${npmExits}\n`
  );
  chmodSync(join(dir, "npm"), 0o755);
  const result = spawnSync(
    "bash",
    ["-e", "-c", stepScript("agent-review.yml", "review", "Run check")],
    {
      cwd: dir,
      env: {
        ...process.env,
        PATH: `${dir}:${process.env.PATH}`,
        DOCS_ONLY: docsOnly,
      },
    }
  );
  return {
    status: result.status,
    calls: readFileSync(join(dir, "calls"), "utf8").split("\n").filter(Boolean),
  };
};

describe("the review run's Run check step", () => {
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
