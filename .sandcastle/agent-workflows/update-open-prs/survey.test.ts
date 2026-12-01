import { spawnSync } from "node:child_process";
import { chmodSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { stepScript } from "../shared/step-script";

const findThem = stepScript(
  "agent-update-open-prs.yml",
  "update",
  "Find the factory's open pull requests"
);

type PullRequest = {
  number: number;
  branch?: string;
  mergeable?: "MERGEABLE" | "CONFLICTING" | "UNKNOWN";
  fork?: boolean;
  queued?: boolean;
  labels?: string[];
};

const node = ({
  number,
  branch = `agent/issue-${number}-1`,
  mergeable = "MERGEABLE",
  fork = false,
  queued = false,
  labels = [],
}: PullRequest) => ({
  number,
  headRefName: branch,
  headRefOid: `sha-${number}`,
  isCrossRepository: fork,
  isInMergeQueue: queued,
  mergeable,
  labels: { nodes: labels.map((name) => ({ name })) },
});

const survey = (lists: PullRequest[][]) => {
  const dir = mkdtempSync(join(tmpdir(), "update-survey-"));
  lists.forEach((list, index) => {
    writeFileSync(
      join(dir, `list-${index}.json`),
      JSON.stringify({
        data: { repository: { pullRequests: { nodes: list.map(node) } } },
      })
    );
  });
  writeFileSync(join(dir, "calls"), "0");
  writeFileSync(
    join(dir, "gh"),
    `#!/bin/sh
[ "$1 $2" = "api graphql" ] || { echo "unexpected gh $*" >&2; exit 1; }
calls=$(cat "${dir}/calls")
echo $((calls + 1)) > "${dir}/calls"
last=${lists.length - 1}
[ "$calls" -gt "$last" ] && calls=$last
cat "${dir}/list-$calls.json"
`
  );
  chmodSync(join(dir, "gh"), 0o755);
  const prs = join(dir, "prs.json");
  const result = spawnSync("bash", ["-c", findThem], {
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      GH_REPO: "owner/repo",
      PRS: prs,
      SETTLE_SECONDS: "0",
    },
  });
  expect(result.stderr).toBe("");
  expect(result.status).toBe(0);
  return JSON.parse(readFileSync(prs, "utf8")) as {
    number: number;
    conflicting: boolean;
  }[];
};

const numbers = (lists: PullRequest[][]) =>
  survey(lists).map(({ number }) => number);

describe("finding the factory's open pull requests", () => {
  it("takes the factory's branches, with what to push against", () => {
    expect(survey([[{ number: 1 }]])).toEqual([
      {
        number: 1,
        branch: "agent/issue-1-1",
        head: "sha-1",
        conflicting: false,
      },
    ]);
  });

  it("leaves a person's branch and a fork's alone", () => {
    expect(
      numbers([
        [
          { number: 1, branch: "label-retry" },
          { number: 2, fork: true },
          { number: 3 },
        ],
      ])
    ).toEqual([3]);
  });

  it.each(["agent:in-progress", "agent:review", "agent:rebase"])(
    "leaves one labelled %s to whoever holds it",
    (label) => {
      expect(
        numbers([[{ number: 1, labels: [label] }, { number: 2 }]])
      ).toEqual([2]);
    }
  );

  it("leaves one in the merge queue there", () => {
    expect(numbers([[{ number: 1, queued: true }, { number: 2 }]])).toEqual([
      2,
    ]);
  });

  it("marks one that conflicts, for a comment", () => {
    expect(survey([[{ number: 1, mergeable: "CONFLICTING" }]])).toMatchObject([
      { number: 1, conflicting: true },
    ]);
  });

  it("asks again while GitHub has not computed mergeable", () => {
    expect(
      survey([
        [{ number: 1, mergeable: "UNKNOWN" }],
        [{ number: 1, mergeable: "CONFLICTING" }],
      ])
    ).toMatchObject([{ number: 1, conflicting: true }]);
  });
});
