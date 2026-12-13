import { execFileSync, spawnSync } from "node:child_process";
import { chmodSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import {
  answersTheDoor,
  type DoorAnswers,
  twoWay,
  withDoor,
} from "../shared/fake-gh-door";
import { putGithubWriteOnPath } from "../shared/fake-github-write";
import { stepScript } from "../shared/step-script";

const publishTheStatus = stepScript(
  "agent-review.yml",
  "review",
  "Publish the verdict as the agent-review status"
);

const HEAD_SHA = "1111111111111111111111111111111111111111";

type Run = {
  push: string;
  fallback?: string;
  check: string;
  status?: { state: string; description: string };
  doorAnswers?: DoorAnswers;
  docsOnly?: string;
  closed?: string;
};

const aCheckoutWithTheReviewsCommit = (): {
  dir: string;
  reviewHead: string;
} => {
  const dir = mkdtempSync(join(tmpdir(), "publish-status-"));
  execFileSync("git", ["init", "-q", dir]);
  execFileSync(
    "git",
    [
      "-c",
      "user.name=test",
      "-c",
      "user.email=test@example.com",
      "commit",
      "-q",
      "--allow-empty",
      "-m",
      "the review's fix",
    ],
    { cwd: dir }
  );
  const reviewHead = execFileSync("git", ["rev-parse", "HEAD"], {
    cwd: dir,
    encoding: "utf8",
  }).trim();
  return { dir, reviewHead };
};

const fakeGh = (dir: string, doorAnswers: DoorAnswers): string => {
  const posted = join(dir, "status");
  writeFileSync(join(dir, "calls"), "");
  writeFileSync(
    join(dir, "gh"),
    `#!/bin/bash
case "$*" in
${answersTheDoor(dir, 7, doorAnswers)}
  "api --method POST repos/owner/repo/statuses/"*) printf '%s\\n' "$@" > "${posted}" ;;
  *) echo "unexpected gh $*" >&2; exit 1 ;;
esac
`
  );
  chmodSync(join(dir, "gh"), 0o755);
  putGithubWriteOnPath(dir);
  return posted;
};

const publish = ({
  push,
  fallback = "",
  check,
  status,
  doorAnswers = twoWay,
  docsOnly = "false",
  closed = "false",
}: Run) => {
  const { dir, reviewHead } = aCheckoutWithTheReviewsCommit();
  if (status) {
    writeFileSync(join(dir, "review-status.json"), JSON.stringify(status));
  }
  const posted = fakeGh(dir, doorAnswers);

  const script = publishTheStatus.replaceAll("/tmp/", `${dir}/tmp/`);
  const result = spawnSync("bash", ["-c", script], {
    cwd: dir,
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      RUNNER_TEMP: dir,
      GH_REPO: "owner/repo",
      PR_NUMBER: "7",
      BASE_REF: "main",
      HEAD_SHA,
      RUN_URL: "https://example.com/run",
      PUSH: push,
      FALLBACK: fallback,
      CHECK: check,
      DOCS_ONLY: docsOnly,
      CLOSED: closed,
    },
  });
  const args = readFileSync(posted, "utf8").split("\n");
  const field = (name: string) =>
    args.find((arg) => arg.startsWith(`${name}=`))?.slice(name.length + 1);
  return {
    ...result,
    reviewHead,
    endpoint: args.find((arg) => arg.startsWith("repos/")),
    state: field("state"),
    description: field("description"),
    calls: readFileSync(join(dir, "calls"), "utf8").split("\n").filter(Boolean),
  };
};

const passing = { state: "success", description: "Both axes pass." };

describe("the agent-review status", () => {
  it("passes the review's own head when the verdict and check pass", () => {
    const { status, endpoint, state, reviewHead } = publish({
      push: "success",
      check: "success",
      status: passing,
    });

    expect(status).toBe(0);
    expect(endpoint).toBe(`repos/owner/repo/statuses/${reviewHead}`);
    expect(state).toBe("success");
  });

  it("fails with the verdict's reason when the verdict fails", () => {
    const { state, description } = publish({
      push: "success",
      check: "success",
      status: { state: "failure", description: "The review left 1 finding." },
    });

    expect([state, description]).toEqual([
      "failure",
      "The review left 1 finding.",
    ]);
  });

  it("fails a passing verdict when check failed after it", () => {
    const { state } = publish({
      push: "success",
      check: "failure",
      status: passing,
    });

    expect(state).toBe("failure");
  });

  it("fails the head it read when the push went to another branch", () => {
    const { endpoint, state } = publish({
      push: "success",
      fallback: "true",
      check: "success",
      status: passing,
    });

    expect(endpoint).toBe(`repos/owner/repo/statuses/${HEAD_SHA}`);
    expect(state).toBe("failure");
  });

  it("fails the head it read when the run broke before its verdict", () => {
    const { endpoint, state } = publish({ push: "skipped", check: "skipped" });

    expect(endpoint).toBe(`repos/owner/repo/statuses/${HEAD_SHA}`);
    expect(state).toBe("failure");
  });
});

describe("the agent-review status on a docs-only diff", () => {
  const docsOnly = {
    push: "success",
    check: "success",
    status: passing,
    docsOnly: "true",
  };

  it("passes when Run check passed without running npm run check", () => {
    expect(publish(docsOnly).state).toBe("success");
  });

  it("fails when a step before Run check failed", () => {
    expect(publish({ ...docsOnly, check: "skipped" })).toMatchObject({
      state: "failure",
      description: "A step after the review failed.",
    });
  });
});

describe("once agent-review is success, the door", () => {
  const passed = { push: "success", check: "success", status: passing };
  const leftForAPerson = ["auto-merge off", "merge:by-hand", "door comment"];

  it("enables auto-merge on the head it passed, for a two-way door", () => {
    const { stderr, status, calls, reviewHead } = publish(passed);

    expect(stderr).toBe("");
    expect(status).toBe(0);
    expect(calls).toEqual([`auto-merge ${reviewHead}`]);
  });

  it.each([
    ["a one-way door", withDoor("one-way")],
    ["no Door line", "## Summary\n\nA change.\n"],
    ["a Door line that reads anything else", withDoor("maybe")],
  ])("leaves auto-merge off on %s, and says so", (_why, body) => {
    expect(
      publish({ ...passed, doorAnswers: { ...twoWay, body } }).calls
    ).toEqual(leftForAPerson);
  });

  it("leaves auto-merge off on a two-way claim that touches a workflow", () => {
    const files = [
      { filename: "README.md" },
      { filename: ".github/workflows/agent-review.yml" },
    ];

    expect(
      publish({ ...passed, doorAnswers: { ...twoWay, files } }).calls
    ).toEqual(leftForAPerson);
  });

  it("leaves auto-merge off, and says so, when the base branch has no door rule", () => {
    const { status, calls } = publish({
      ...passed,
      doorAnswers: { ...twoWay, rule: "missing" },
    });

    expect(status).toBe(0);
    expect(calls).toEqual(leftForAPerson);
  });

  it("leaves the pull request to a person, and says so, when GitHub refuses auto-merge", () => {
    const { status, calls } = publish({
      ...passed,
      doorAnswers: { ...twoWay, autoMerge: "refused" },
    });

    expect(status).toBe(0);
    expect(calls).toEqual(["auto-merge refused", ...leftForAPerson]);
  });

  it("is not read when agent-review fails", () => {
    const { state, calls } = publish({ ...passed, check: "failure" });

    expect(state).toBe("failure");
    expect(calls).toEqual([]);
  });
});

describe("once the pull request is closed", () => {
  it("posts agent-review, and reads no door", () => {
    const { status, state, calls } = publish({
      push: "success",
      check: "success",
      status: passing,
      closed: "true",
    });

    expect([status, state, calls]).toEqual([0, "success", []]);
  });
});
