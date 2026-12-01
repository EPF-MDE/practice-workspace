import { spawnSync } from "node:child_process";
import { chmodSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { stepScript } from "../shared/step-script";

const transition = stepScript(
  "agent-implement.yml",
  "implement",
  "Transition labels"
);

const ADD = "issue edit 42 --add-label agent:in-progress";

const run = (failures: number) => {
  const dir = mkdtempSync(join(tmpdir(), "transition-labels-"));
  writeFileSync(join(dir, "calls"), "");
  writeFileSync(join(dir, "failures"), String(failures));
  writeFileSync(
    join(dir, "gh"),
    `#!/bin/bash
echo "gh $*" >> "${dir}/calls"
if [ "$*" = "${ADD}" ]; then
  left=$(cat "${dir}/failures")
  if [ "$left" -gt 0 ]; then
    echo $((left - 1)) > "${dir}/failures"
    echo "GraphQL: Something went wrong while executing your query." >&2
    exit 1
  fi
fi
`
  );
  writeFileSync(
    join(dir, "sleep"),
    `#!/bin/bash
echo "sleep $*" >> "${dir}/calls"
`
  );
  chmodSync(join(dir, "gh"), 0o755);
  chmodSync(join(dir, "sleep"), 0o755);
  const result = spawnSync("bash", ["-e", "-c", transition], {
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      ISSUE_NUMBER: "42",
    },
  });
  const calls = readFileSync(join(dir, "calls"), "utf8")
    .split("\n")
    .filter(Boolean);
  return {
    status: result.status,
    tries: calls.filter((call) => call === `gh ${ADD}`).length,
    sleeps: calls.filter((call) => call.startsWith("sleep ")),
  };
};

describe("the implement run's Transition labels step", () => {
  it("adds agent:in-progress once when GitHub answers", () => {
    expect(run(0)).toEqual({ status: 0, tries: 1, sleeps: [] });
  });

  it("tries again after a failure GitHub recovers from", () => {
    expect(run(2)).toEqual({
      status: 0,
      tries: 3,
      sleeps: ["sleep 5", "sleep 15"],
    });
  });

  it("fails the run after three failed tries", () => {
    expect(run(3)).toEqual({
      status: 1,
      tries: 3,
      sleeps: ["sleep 5", "sleep 15"],
    });
  });
});
