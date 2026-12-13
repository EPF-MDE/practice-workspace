import { spawnSync } from "node:child_process";
import { chmodSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { parse } from "yaml";
import { describeWhereBashRunsTheStep } from "../shared/bash-version";
import { putGithubWriteOnPath, removeLabel } from "../shared/fake-github-write";
import { stepScript } from "../shared/step-script";
import { reviewStatus } from "./status";

const decide = stepScript(
  "agent-review.yml",
  "request",
  "Find whether the request is already answered"
);

const BROKE_BEFORE_ITS_VERDICT =
  /description="(The review run broke[^"]*)"/.exec(
    stepScript(
      "agent-review.yml",
      "review",
      "Publish the verdict as the agent-review status"
    )
  )?.[1];

const THIS_RUN = 20;
const OTHER_RUN = 10;
const REQUESTED = "2026-12-11T10:50:12Z";
const BEFORE = "2026-12-11T10:30:00Z";
const AFTER = "2026-12-11T11:20:00Z";
const runUrl = (run: number) => `https://github.com/R/actions/runs/${run}`;

type Status = {
  state: string;
  description: string;
  created_at: string;
  target_url?: string;
};

type Head = {
  status?: Status;
  otherRun?: string;
  failing?: string;
};

const pending = (run: number): Status => ({
  state: "pending",
  description: "The review is reading this head.",
  created_at: REQUESTED,
  target_url: runUrl(run),
});
const verdict = (
  at: string,
  description = "Both axes pass, and the review left no finding.",
  state = "success"
): Status => ({
  state,
  description,
  created_at: at,
  target_url: runUrl(OTHER_RUN),
});

const decideOn = ({ status, otherRun = "in_progress", failing }: Head) => {
  const dir = mkdtempSync(join(tmpdir(), "review-answered-"));
  const statuses = [
    { context: "check", state: "success", created_at: AFTER },
    ...(status === undefined ? [] : [{ context: "agent-review", ...status }]),
  ];
  writeFileSync(join(dir, "status.json"), JSON.stringify({ statuses }));
  writeFileSync(join(dir, "calls"), "");
  writeFileSync(
    join(dir, "gh"),
    `#!/bin/bash
echo "GH_TOKEN=$GH_TOKEN gh $*" >> "${dir}/calls"
case "$*" in
  "${failing ?? "never"}"*) echo "HTTP 502" >&2; exit 1 ;;
  "pr view 7 --json headRefOid --jq .headRefOid") echo "abc1234def" ;;
  "api repos/R/actions/runs/${THIS_RUN} --jq .created_at") echo "${REQUESTED}" ;;
  "api repos/R/actions/runs/${OTHER_RUN} --jq .status") echo "${otherRun}" ;;
  "api repos/R/commits/abc1234def/status --jq "*) jq "\${@: -1}" "${dir}/status.json" ;;
  *) echo "unexpected gh $*" >&2; exit 1 ;;
esac
`
  );
  chmodSync(join(dir, "gh"), 0o755);
  const output = join(dir, "output");
  writeFileSync(output, "");
  const result = spawnSync("bash", ["-c", decide], {
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      GH_REPO: "R",
      PR_NUMBER: "7",
      RUN_ID: String(THIS_RUN),
      GH_TOKEN: "the-factory-pat",
      ACTIONS_TOKEN: "the-github-token",
      GITHUB_OUTPUT: output,
    },
  });
  expect(result.status).toBe(0);
  return {
    answered: readFileSync(output, "utf8"),
    log: result.stdout,
    calls: readFileSync(join(dir, "calls"), "utf8"),
  };
};

describeWhereBashRunsTheStep("a request a review already answers", () => {
  it("is answered by another review run still in progress on the head", () => {
    const { answered, log } = decideOn({ status: pending(OTHER_RUN) });

    expect(answered).toBe("answered=true\n");
    expect(log).toMatch(/^::notice::.*actions\/runs\/10.*abc1234/m);
  });

  it("is answered by a verdict set after the request", () => {
    const { answered, log } = decideOn({ status: verdict(AFTER) });

    expect(answered).toBe("answered=true\n");
    expect(log).toMatch(/^::notice::.*actions\/runs\/10.*abc1234/m);
  });

  it.each([
    [
      "a failing verdict",
      verdict(AFTER, "The verdict requests changes.", "failure"),
    ],
    [
      "check failing after the review",
      verdict(AFTER, "npm run check failed after the review.", "failure"),
    ],
  ])("is answered by %s set after the request", (_, status) => {
    expect(decideOn({ status }).answered).toBe("answered=true\n");
  });

  it("reads the run with the GITHUB_TOKEN and the head with FACTORY_PAT", () => {
    const { calls } = decideOn({ status: pending(OTHER_RUN) });

    expect(calls).toContain(
      "GH_TOKEN=the-github-token gh api repos/R/actions/runs/20 "
    );
    expect(calls).toContain(
      "GH_TOKEN=the-github-token gh api repos/R/actions/runs/10 "
    );
    expect(calls).toContain("GH_TOKEN=the-factory-pat gh pr view 7 ");
    expect(calls).toContain(
      "GH_TOKEN=the-factory-pat gh api repos/R/commits/abc1234def/status "
    );
  });
});

const UNANSWERED: [string, Head][] = [
  ["a head no review has read", {}],
  ["a verdict set before the request", { status: verdict(BEFORE) }],
  ["this run's own pending status, on a re-run", { status: pending(THIS_RUN) }],
  [
    "this run's own verdict, on a re-run",
    { status: { ...verdict(AFTER), target_url: runUrl(THIS_RUN) } },
  ],
  [
    "a pending status whose run has completed",
    { status: pending(OTHER_RUN), otherRun: "completed" },
  ],
  [
    "a pending status from no run",
    { status: { ...pending(OTHER_RUN), target_url: undefined } },
  ],
  [
    "a setup that failed, or no agent slot, after the request",
    {
      status: verdict(AFTER, BROKE_BEFORE_ITS_VERDICT ?? "", "failure"),
    },
  ],
  [
    "no verdict after the request",
    {
      status: verdict(
        AFTER,
        reviewStatus(undefined, [], { open: 0, unapplied: 0 }).description,
        "failure"
      ),
    },
  ],
  [
    "GitHub failing to say the head",
    { status: verdict(AFTER), failing: "pr view" },
  ],
  [
    "GitHub failing to say the status",
    { status: verdict(AFTER), failing: "api repos/R/commits" },
  ],
  [
    "GitHub failing to say whether the pending run is in progress",
    { status: pending(OTHER_RUN), failing: "api repos/R/actions/runs/10" },
  ],
];

describeWhereBashRunsTheStep("a request the review runs for", () => {
  it.each(UNANSWERED)("runs on %s", (_, head) => {
    expect(decideOn(head).answered).toBe("answered=false\n");
  });
});

describe("reading agent-review.yml's own statuses", () => {
  it("finds the description the review publishes when it broke before its verdict", () => {
    expect(BROKE_BEFORE_ITS_VERDICT).toBeDefined();
  });
});

describeWhereBashRunsTheStep("taking off the answered request", () => {
  it("removes agent:review and touches no other label", () => {
    const dir = mkdtempSync(join(tmpdir(), "review-answered-label-"));
    writeFileSync(
      join(dir, "gh"),
      `#!/bin/bash\necho "gh $*" >> "${dir}/calls"\n`
    );
    chmodSync(join(dir, "gh"), 0o755);
    putGithubWriteOnPath(dir);
    const result = spawnSync(
      "bash",
      [
        "-c",
        stepScript(
          "agent-review.yml",
          "request",
          "Take off the answered request"
        ),
      ],
      {
        env: {
          ...process.env,
          PATH: `${dir}:${process.env.PATH}`,
          GH_REPO: "R",
          PR_NUMBER: "7",
        },
      }
    );

    expect(result.status).toBe(0);
    expect(readFileSync(join(dir, "calls"), "utf8")).toBe(
      `gh ${removeLabel("R", 7, "agent:review")}\n`
    );
  });
});

describe("the review job", () => {
  const { review } = parse(
    readFileSync(
      join(import.meta.dirname, "../../../.github/workflows/agent-review.yml"),
      "utf8"
    )
  ).jobs as Record<string, { needs?: string; if?: string }>;

  it("runs after the request, unless it found the request answered", () => {
    expect(review?.needs).toBe("request");
    expect(review?.if).toContain("needs.request.outputs.answered != 'true'");
  });

  it("runs too when the request job itself failed, but only for agent:review", () => {
    expect(review?.if).toContain("!cancelled()");
    expect(review?.if).toContain("github.event.label.name == 'agent:review'");
  });
});
