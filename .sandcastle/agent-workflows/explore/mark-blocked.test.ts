import { spawnSync } from "node:child_process";
import { chmodSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { addLabel, putGithubWriteOnPath } from "../shared/fake-github-write";
import { stepScript } from "../shared/step-script";

const markBlocked = stepScript(
  "agent-explore.yml",
  "finish",
  "Mark blocked on failure"
);

const failARun = (labels: Record<number, string[]>, readFails: number) => {
  const dir = mkdtempSync(join(tmpdir(), "mark-blocked-"));
  writeFileSync(join(dir, "writes"), "");
  writeFileSync(join(dir, "read-failures"), String(readFails));
  const reads = Object.entries(labels).map(
    ([n, names]) =>
      `  "api --paginate repos/R/issues/${n}/labels --jq .[].name") printf '%s\\n' ${names.join(" ")} ;;`
  );
  writeFileSync(
    join(dir, "gh"),
    `#!/bin/bash
case "$*" in
  "api --paginate "*)
    left=$(cat "${dir}/read-failures")
    if [ "$left" -gt 0 ]; then
      echo $((left - 1)) > "${dir}/read-failures"
      echo "gh: 504 Gateway Timeout (HTTP 504)" >&2; exit 1
    fi ;;
esac
case "$*" in
${reads.join("\n")}
  "api --method "*) echo "$*" >> "${dir}/writes" ;;
  *) echo "unexpected gh $*" >&2; exit 1 ;;
esac
`
  );
  chmodSync(join(dir, "gh"), 0o755);
  putGithubWriteOnPath(dir);
  const result = spawnSync("bash", ["-c", markBlocked], {
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      GH_REPO: "R",
      BATCH: JSON.stringify(Object.keys(labels).map(Number)),
      RUN_URL: "https://run",
    },
  });
  return {
    status: result.status,
    writes: readFileSync(join(dir, "writes"), "utf8")
      .split("\n")
      .filter(Boolean),
  };
};

describe("explore's Mark blocked step, when GitHub fails for a while", () => {
  it("reads the labels again until GitHub answers, then blocks the issue", () => {
    const { status, writes } = failARun(
      { 7: ["agent:in-progress"], 8: ["agent:planned"] },
      3
    );

    expect(status).toBe(0);
    expect(writes[0]).toBe(addLabel("R", 7, "agent:blocked"));
    expect(writes).toHaveLength(2);
  });

  it("fails, red, when GitHub never answers the read", () => {
    const { status, writes } = failARun({ 7: ["agent:in-progress"] }, 1000);

    expect(status).not.toBe(0);
    expect(writes).toEqual([]);
  });
});
