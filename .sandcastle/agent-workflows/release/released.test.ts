import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { stepScript } from "../shared/step-script";

const theVersionTagged = stepScript(
  "version.yml",
  "version",
  "The version this run tagged"
);

const run = (published: string) => {
  const dir = mkdtempSync(join(tmpdir(), "released-"));
  const output = join(dir, "output");
  writeFileSync(output, "");
  const result = spawnSync(
    "bash",
    ["-eo", "pipefail", "-c", theVersionTagged],
    {
      cwd: dir,
      encoding: "utf8",
      env: { ...process.env, PUBLISHED: published, GITHUB_OUTPUT: output },
    }
  );
  return { ...result, output: readFileSync(output, "utf8") };
};

describe("version.yml's version for the build jobs", () => {
  it("is the version changesets/action published", () => {
    const { status, output } = run(
      '[{"name":"practice-workspace","version":"0.2.2"}]'
    );

    expect(status).toBe(0);
    expect(output).toBe("version=0.2.2\n");
  });

  it("fails, giving no version, when the action published nothing", () => {
    const { status, output } = run("[]");

    expect(status).not.toBe(0);
    expect(output).toBe("");
  });
});
