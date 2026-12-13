import { spawnSync } from "node:child_process";
import { chmodSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { reviewStatus } from "../review/status";
import {
  answersTheDoor,
  type DoorAnswers,
  twoWay,
  withDoor,
} from "../shared/fake-gh-door";
import {
  ACTIONS_TOKEN,
  aPerson,
  mentionsIn,
  tellThePerson,
} from "../shared/fake-gh-tell";
import { putGithubWriteOnPath, removeLabel } from "../shared/fake-github-write";
import { stepScript } from "../shared/step-script";

const acceptTheFindings = stepScript(
  "agent-accept.yml",
  "accept",
  "Accept the findings"
);

const HEAD = "2222222222222222222222222222222222222222";

const passingVerdict = "## Standards: PASS\nOne line.\n\n## Spec: PASS\nMet.\n";
const failingVerdict =
  "## Standards: PASS\nOne line.\n\n## Spec: CHANGES REQUESTED\nMissing.\n";

type Status = {
  context: string;
  state: string;
  description: string;
  creator: { login: string };
};

const reviewLeftFindings: Status = {
  context: "agent-review",
  state: "failure",
  description: reviewStatus(passingVerdict, 1).description,
  creator: { login: "factory" },
};

type PullRequest = {
  sender: string;
  permissions: Record<string, string>;
  statusPages: Status[][];
  threadPages: boolean[][];
  doorAnswers: DoorAnswers;
};

const ready: PullRequest = {
  sender: "instructor",
  permissions: { instructor: "admin", factory: "admin" },
  statusPages: [
    [
      {
        context: "check",
        state: "success",
        description: "",
        creator: { login: "github-actions[bot]" },
      },
      reviewLeftFindings,
      {
        ...reviewLeftFindings,
        description: "The review is reading this head.",
      },
    ],
  ],
  threadPages: [[true, true], [true]],
  doorAnswers: twoWay,
};

const threadPage = (page: boolean[], index: number, pages: number) =>
  JSON.stringify({
    data: {
      repository: {
        pullRequest: {
          reviewThreads: {
            nodes: page.map((isResolved) => ({ isResolved })),
            pageInfo: {
              hasNextPage: index < pages - 1,
              endCursor: String(index),
            },
          },
        },
      },
    },
  });

const writeWhatGitHubAnswers = (dir: string, pr: PullRequest) => {
  writeFileSync(join(dir, "head"), JSON.stringify({ headRefOid: HEAD }));
  writeFileSync(
    join(dir, "statuses"),
    pr.statusPages.map((page) => JSON.stringify(page)).join("\n")
  );
  writeFileSync(
    join(dir, "threads"),
    pr.threadPages
      .map((page, index) => threadPage(page, index, pr.threadPages.length))
      .join("\n")
  );
  writeFileSync(join(dir, "calls"), "");
  writeFileSync(join(dir, "output"), "");
};

const fakeGh = (pr: PullRequest): string => {
  const dir = mkdtempSync(join(tmpdir(), "accept-"));
  writeWhatGitHubAnswers(dir, pr);
  const permissionCases = Object.entries(pr.permissions).map(
    ([login, permission]) =>
      `  "api repos/owner/repo/collaborators/${login}/permission") echo '{"permission":"${permission}"}' ;;`
  );
  writeFileSync(
    join(dir, "gh"),
    `#!/bin/bash
case "$*" in
${answersTheDoor(dir, 7, pr.doorAnswers)}
${permissionCases.join("\n")}
  "api repos/owner/repo/collaborators/"*) echo '{"message":"Not Found"}'; exit 1 ;;
  "${removeLabel("owner/repo", 7, "agent:accept")}") echo "unlabel" >> "${dir}/calls" ;;
  "pr view 7 --json headRefOid") cat "${dir}/head" ;;
  "api --paginate repos/owner/repo/commits/${HEAD}/statuses?per_page=100") cat "${dir}/statuses" ;;
  "api graphql --paginate "*"-F owner=owner -F name=repo -F number=7") cat "${dir}/threads" ;;
  "api --method POST repos/owner/repo/statuses/"*)
    echo "status" >> "${dir}/calls"
    printf '%s\\n' "$@" > "${dir}/status" ;;
  *) echo "unexpected gh $*" >&2; exit 1 ;;
esac
`
  );
  chmodSync(join(dir, "gh"), 0o755);
  putGithubWriteOnPath(dir);
  return dir;
};

const accept = (pr: PullRequest) => {
  const dir = fakeGh(pr);
  const result = spawnSync("bash", ["-c", acceptTheFindings], {
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      GH_REPO: "owner/repo",
      PR_NUMBER: "7",
      BASE_REF: "main",
      FACTORY_PAT: "factory-pat",
      RUNNER_TEMP: dir,
      SENDER: pr.sender,
      RUN_URL: "https://example.com/run",
      GITHUB_OUTPUT: join(dir, "output"),
    },
  });
  const calls = readFileSync(join(dir, "calls"), "utf8")
    .split("\n")
    .filter(Boolean);
  const posted = calls.includes("status")
    ? readFileSync(join(dir, "status"), "utf8").split("\n")
    : [];
  const field = (name: string) =>
    posted.find((arg) => arg.startsWith(`${name}=`))?.slice(name.length + 1);
  return {
    status: result.status,
    stderr: result.stderr,
    calls,
    endpoint: posted.find((arg) => arg.startsWith("repos/")),
    state: field("state"),
    context: field("context"),
    description: field("description") ?? "",
    output: readFileSync(join(dir, "output"), "utf8"),
  };
};

const refused = ["unlabel", "comment"];

describe("agent:accept, when every check holds", () => {
  it("passes agent-review on the reviewed head once a writer accepts, then removes the label", () => {
    const { status, stderr, calls, endpoint, state, context, description } =
      accept(ready);

    expect(stderr).toBe("");
    expect(status).toBe(0);
    expect(calls).toEqual(["unlabel", "status", `auto-merge ${HEAD}`]);
    expect(endpoint).toBe(`repos/owner/repo/statuses/${HEAD}`);
    expect([context, state]).toEqual(["agent-review", "success"]);
    expect(description).toContain("instructor");
    expect(description.length).toBeLessThanOrEqual(140);
  });
  it("reads the newest agent-review status when the statuses span pages", () => {
    const { calls } = accept({
      ...ready,
      statusPages: [
        [reviewLeftFindings],
        [{ ...reviewLeftFindings, state: "success" }],
      ],
    });

    expect(calls).toEqual(["unlabel", "status", `auto-merge ${HEAD}`]);
  });
});

describe("agent:accept, once agent-review is success, reads the door", () => {
  const leftForAPerson = [
    "unlabel",
    "status",
    "auto-merge off",
    "merge:by-hand",
    "door comment",
  ];

  it.each([
    ["a one-way door", withDoor("one-way")],
    ["no Door line", "## Summary\n\nA change.\n"],
    ["a Door line that reads anything else", withDoor("two-way, I think")],
  ])("leaves auto-merge off on %s, and says so", (_why, body) => {
    expect(
      accept({ ...ready, doorAnswers: { ...twoWay, body } }).calls
    ).toEqual(leftForAPerson);
  });

  it("leaves auto-merge off, and says so, when the door cannot be read or GitHub refuses it", () => {
    expect(
      accept({ ...ready, doorAnswers: { ...twoWay, rule: "missing" } }).calls
    ).toEqual(leftForAPerson);
    expect(
      accept({ ...ready, doorAnswers: { ...twoWay, autoMerge: "refused" } })
        .calls
    ).toEqual([
      "unlabel",
      "status",
      "auto-merge refused",
      "auto-merge off",
      "merge:by-hand",
      "door comment",
    ]);
  });

  it("leaves auto-merge off on a two-way claim that touches a workflow", () => {
    const files = [{ filename: ".github/workflows/agent-review.yml" }];

    expect(
      accept({ ...ready, doorAnswers: { ...twoWay, files } }).calls
    ).toEqual(leftForAPerson);
  });
});

describe("agent:accept, when a check fails", () => {
  it("refuses a sender without write access", () => {
    const { status, calls } = accept({
      ...ready,
      sender: "triager",
      permissions: { ...ready.permissions, triager: "read" },
    });

    expect(status).toBe(0);
    expect(calls).toEqual(refused);
  });

  it("refuses a sender who is not a collaborator", () => {
    expect(accept({ ...ready, sender: "stranger" }).calls).toEqual(refused);
  });

  it("refuses a head that moved after the review's status", () => {
    expect(accept({ ...ready, statusPages: [[]] }).calls).toEqual(refused);
  });
});

describe("agent:accept, when the review's status is not one to accept", () => {
  it("refuses when the review has not finished on the head", () => {
    const pending = { ...reviewLeftFindings, state: "pending" };

    expect(
      accept({ ...ready, statusPages: [[pending, reviewLeftFindings]] }).calls
    ).toEqual(refused);
  });

  it.each([
    ["an axis failed as well", reviewStatus(failingVerdict, 1).description],
    ["the run broke", "The review run broke before its verdict."],
    ["check failed", "npm run check failed after the review."],
    [
      "the fixes went to another branch",
      "The fixes went to another branch: keep one of the two pull requests.",
    ],
  ])("refuses a failure where %s", (_why, description) => {
    expect(
      accept({
        ...ready,
        statusPages: [[{ ...reviewLeftFindings, description }]],
      }).calls
    ).toEqual(refused);
  });

  it("refuses a status no writer posted", () => {
    const byAWorkflow = {
      ...reviewLeftFindings,
      creator: { login: "github-actions[bot]" },
    };

    expect(accept({ ...ready, statusPages: [[byAWorkflow]] }).calls).toEqual(
      refused
    );
  });

  it("refuses while a review thread on a later page is not resolved", () => {
    expect(
      accept({
        ...ready,
        threadPages: [
          [true, true],
          [true, false],
        ],
      }).calls
    ).toEqual(refused);
  });
});

describe("agent:accept tells the person a pull request waits for", () => {
  const stopOf = (output: string) => output.match(/^stop=(.*)$/m)?.[1] ?? "";
  const tell = (stop: string) =>
    tellThePerson({
      workflow: "agent-accept.yml",
      env: { PR_NUMBER: "7", STOP: stop },
    });

  it("says why a person merges it, and the command, when it leaves merge:by-hand on", () => {
    const { output } = accept({
      ...ready,
      doorAnswers: { ...twoWay, body: withDoor("one-way") },
    });

    const { status, told } = tell(stopOf(output));

    expect(status).toBe(0);
    expect(told).toHaveLength(1);
    expect(told[0]?.token).toBe(ACTIONS_TOKEN);
    expect(told[0]?.body).toContain("Door line reads `one-way`");
    expect(told[0]?.body).toContain("gh pr merge 7");
    expect(mentionsIn(told[0]?.body ?? "")).toEqual([aPerson.login]);
  });

  it("hands the tell job no stop when a two-way door goes to the merge queue", () => {
    expect(stopOf(accept(ready).output)).toBe("");
  });
});
