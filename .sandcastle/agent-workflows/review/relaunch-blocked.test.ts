import { spawnSync } from "node:child_process";
import { chmodSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { stepScript } from "../shared/step-script";

const step = (name: string) =>
  stepScript("agent-relaunch-blocked-reviews.yml", "relaunch", name);

const FACTORY = "factory-bot";
const MAIN = "c0ffee1234";

type Comment = { author?: string; body: string; at: string };
type Review = { author?: string; at: string; findings: number };

type Status = { by?: string; description: string };

type PullRequest = {
  number: number;
  labels?: string[];
  fork?: boolean;
  queued?: boolean;
  mergeable?: string;
  comments?: Comment[];
  reviews?: Review[];
  status?: string | Status;
};

const footer = "\n---\n\nReviewed by the review workflow — [logs](u).";
const setupFailed = (at: string): Comment => ({
  at,
  body: `The review never started: setup failed at step **Install dependencies** (infra), no agent ran.${footer}`,
});
const noSlot = (at: string): Comment => ({
  at,
  body: `The review never started: no agent slot came free in three hours (ADR-0018).${footer}`,
});
const verdict = (at: string, standards: string, spec: string): Comment => ({
  at,
  body: `## Standards: ${standards}\n\nok\n\n## Spec: ${spec}\n\nok\n${footer}`,
});
const marker = (at: string, sha = "0ld5ha"): Comment => ({
  at,
  body: `<!-- factory:relaunch ${sha} -->\nIts review starts again.`,
});
const rerunUnderWay = (at: string): Comment => ({
  at,
  body: "<!-- factory:rerun-setup 9 -->\nThe review's setup failed. It is re-running once.",
});
const CHECK_FAILED = "npm run check failed after the review.";

const statusContext = ({ by = FACTORY, description }: Status) => ({
  description,
  creator: { login: by },
});

const node = ({
  number,
  labels = ["agent:blocked"],
  fork = false,
  queued = false,
  mergeable = "MERGEABLE",
  comments = [],
  reviews = [],
  status,
}: PullRequest) => ({
  number,
  isCrossRepository: fork,
  isInMergeQueue: queued,
  mergeable,
  labels: { nodes: labels.map((name) => ({ name })) },
  comments: {
    nodes: comments.map(({ author = FACTORY, body, at }) => ({
      author: { login: author },
      body,
      createdAt: at,
    })),
  },
  reviews: {
    nodes: reviews.map(({ author = FACTORY, at, findings }) => ({
      author: { login: author },
      createdAt: at,
      comments: { totalCount: findings },
    })),
  },
  commits: {
    nodes: [
      {
        commit: {
          status:
            status === undefined
              ? null
              : {
                  context: statusContext(
                    typeof status === "string"
                      ? { description: status }
                      : status
                  ),
                },
        },
      },
    ],
  },
});

const relaunched = (prs: PullRequest[], limit = 4) => {
  const dir = mkdtempSync(join(tmpdir(), "relaunch-find-"));
  writeFileSync(
    join(dir, "list.json"),
    JSON.stringify({
      data: { repository: { pullRequests: { nodes: prs.map(node) } } },
    })
  );
  writeFileSync(
    join(dir, "gh"),
    `#!/bin/bash
case "$1 $2" in
  "api user") echo "${FACTORY}" ;;
  "api graphql") cat "${dir}/list.json" ;;
  *) echo "unexpected gh $*" >&2; exit 1 ;;
esac
`
  );
  chmodSync(join(dir, "gh"), 0o755);
  const found = join(dir, "prs.json");
  const result = spawnSync(
    "bash",
    ["-c", step("Find the blocked pull requests to relaunch")],
    {
      encoding: "utf8",
      env: {
        ...process.env,
        PATH: `${dir}:${process.env.PATH}`,
        GH_REPO: "owner/repo",
        MAIN_SHA: MAIN,
        RELAUNCH_LIMIT: String(limit),
        PRS: found,
      },
    }
  );
  expect(result.stderr).toBe("");
  expect(result.status).toBe(0);
  return (JSON.parse(readFileSync(found, "utf8")) as { number: number }[]).map(
    ({ number }) => number
  );
};

const T1 = "2026-12-10T10:00:00Z";
const T2 = "2026-12-10T11:00:00Z";
const T3 = "2026-12-10T12:00:00Z";

const LEFT_FOR_A_PERSON: [string, PullRequest][] = [
  [
    "whose verdict has an axis that cannot be read",
    {
      number: 4,
      comments: [verdict(T1, "MOSTLY FINE", "PASS")],
      status: CHECK_FAILED,
    },
  ],
  [
    "whose verdict requested changes and left a finding for a person",
    {
      number: 4,
      comments: [verdict(T1, "CHANGES REQUESTED", "PASS")],
      reviews: [{ at: T2, findings: 1 }],
      status: CHECK_FAILED,
    },
  ],
  [
    "whose review left a finding for a person",
    {
      number: 4,
      comments: [verdict(T1, "PASS", "PASS")],
      reviews: [{ at: T2, findings: 1 }],
      status: CHECK_FAILED,
    },
  ],
  [
    "whose verdict left a finding outside the diff",
    {
      number: 4,
      comments: [
        {
          at: T1,
          body: `## Standards: PASS\n\nok\n\n**Left**\n\n- **A finding**, at \`a.ts:1\`\n\n## Spec: PASS\n\nok\n${footer}`,
        },
      ],
      status: CHECK_FAILED,
    },
  ],
  [
    "whose review broke after the agent ran",
    {
      number: 4,
      comments: [verdict(T1, "PASS", "PASS")],
      status: "The review run broke before its verdict.",
    },
  ],
  [
    "whose check status someone else set",
    {
      number: 4,
      comments: [verdict(T1, "PASS", "PASS")],
      status: { by: "stranger", description: CHECK_FAILED },
    },
  ],
  [
    "whose setup verdict someone else wrote",
    { number: 4, comments: [{ ...setupFailed(T1), author: "stranger" }] },
  ],
  [
    "not labelled agent:blocked",
    { number: 4, labels: [], comments: [setupFailed(T1)] },
  ],
  [
    "an agent is working on",
    {
      number: 4,
      labels: ["agent:blocked", "agent:in-progress"],
      comments: [setupFailed(T1)],
    },
  ],
  ["from a fork", { number: 4, fork: true, comments: [setupFailed(T1)] }],
  [
    "in the merge queue",
    { number: 4, queued: true, comments: [setupFailed(T1)] },
  ],
  [
    "that conflicts with main",
    { number: 4, mergeable: "CONFLICTING", comments: [setupFailed(T1)] },
  ],
  [
    "whose failed setup is being re-run",
    { number: 4, comments: [setupFailed(T1), rerunUnderWay(T2)] },
  ],
  ["with no review", { number: 4 }],
];

describe("leaving a blocked pull request for a person", () => {
  it.each(LEFT_FOR_A_PERSON)("does not relaunch one %s", (_, pr) => {
    expect(relaunched([pr])).toEqual([]);
  });
});

describe("relaunching blocked reviews when main turns green", () => {
  it("relaunches a review whose setup failed, or that found no slot", () => {
    expect(
      relaunched([
        { number: 1, comments: [setupFailed(T1)] },
        { number: 2, comments: [noSlot(T1)] },
      ])
    ).toEqual([1, 2]);
  });

  it("still reads the verdict under the tell job's comment, which is not the factory's", () => {
    const told: Comment = {
      at: T2,
      author: "github-actions[bot]",
      body: "**It is blocked:** `npm run check` failed after the review.",
    };

    expect(
      relaunched([
        {
          number: 3,
          comments: [verdict(T1, "PASS", "PASS"), told],
          status: CHECK_FAILED,
        },
      ])
    ).toEqual([3]);
  });

  it.each([
    ["PASS", "PASS"],
    ["CHANGES REQUESTED", "PASS"],
    ["PASS", "CHANGES REQUESTED"],
  ])(
    "relaunches a review that left no finding and failed only on check, at %s and %s",
    (standards, spec) => {
      expect(
        relaunched([
          {
            number: 3,
            comments: [verdict(T1, standards, spec)],
            status: CHECK_FAILED,
          },
        ])
      ).toEqual([3]);
    }
  );
});

describe("relaunching once per commit of main", () => {
  it("does not relaunch a pull request already relaunched on this main", () => {
    expect(
      relaunched([{ number: 1, comments: [setupFailed(T1), marker(T2, MAIN)] }])
    ).toEqual([]);
  });

  it("relaunches a re-run's own setup failure", () => {
    expect(
      relaunched([
        {
          number: 1,
          comments: [setupFailed(T1), rerunUnderWay(T2), setupFailed(T3)],
        },
      ])
    ).toEqual([1]);
  });

  it("relaunches a setup failure again on a newer main", () => {
    expect(
      relaunched([{ number: 1, comments: [marker(T1), setupFailed(T2)] }])
    ).toEqual([1]);
  });

  it("relaunches a check failure only once, not after a relaunch", () => {
    expect(
      relaunched([
        {
          number: 3,
          comments: [
            verdict(T1, "PASS", "PASS"),
            marker(T2),
            verdict(T3, "PASS", "PASS"),
          ],
          status: CHECK_FAILED,
        },
      ])
    ).toEqual([]);
  });

  it("relaunches at most the limit, oldest first", () => {
    expect(
      relaunched(
        [5, 6, 7].map((number) => ({ number, comments: [setupFailed(T1)] })),
        2
      )
    ).toEqual([5, 6]);
  });
});

describe("relaunching one pull request", () => {
  const relaunch = (failingCall?: string) => {
    const dir = mkdtempSync(join(tmpdir(), "relaunch-each-"));
    const prs = join(dir, "prs.json");
    writeFileSync(
      prs,
      JSON.stringify([{ number: 1, why: "its setup failed" }])
    );
    writeFileSync(join(dir, "calls"), "");
    writeFileSync(
      join(dir, "github-write"),
      `#!/bin/bash
echo "github-write $1 $2" >> "${dir}/calls"
[ "$1" = "${failingCall ?? ""}" ] && exit 1
exit 0
`
    );
    chmodSync(join(dir, "github-write"), 0o755);
    const result = spawnSync("bash", ["-c", step("Relaunch each one")], {
      encoding: "utf8",
      env: {
        ...process.env,
        PATH: `${dir}:${process.env.PATH}`,
        MAIN_SHA: MAIN,
        PRS: prs,
      },
    });
    expect(result.status).toBe(0);
    return readFileSync(join(dir, "calls"), "utf8").trim().split("\n");
  };

  it("leaves the marker, then puts agent:review on", () => {
    expect(relaunch()).toEqual([
      "github-write comment 1",
      "github-write label 1",
    ]);
  });

  it("puts no label on when the marker could not go on", () => {
    expect(relaunch("comment")).not.toContain("github-write label 1");
  });
});

describe("reading what agent-review.yml writes", () => {
  const review = readFileSync(
    join(import.meta.dirname, "../../../.github/workflows/agent-review.yml"),
    "utf8"
  );
  const find = step("Find the blocked pull requests to relaunch");

  it.each([
    "The review never started: setup failed",
    "The review never started: no agent slot",
    "Reviewed by the review workflow",
    CHECK_FAILED,
  ])("matches the words agent-review.yml writes: %s", (words) => {
    expect(find).toContain(words);
    expect(review).toContain(words);
  });
});
