import { spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import {
  answersTheDoor,
  type DoorAnswers,
  twoWay,
  withDoor,
} from "../shared/fake-gh-door";
import { addLabel, putGithubWriteOnPath } from "../shared/fake-github-write";
import {
  ACTIONS_TOKEN,
  AT,
  aBot,
  asArtifacts,
  type Author,
  aPerson,
  mentionsIn,
  stopsOf,
  tellThePerson,
} from "../shared/fake-gh-tell";
import { stepScript } from "../shared/step-script";
import { writeExecutable } from "../shared/test-shell";

const RUN_URL = "https://example.com/run";
const HEAD_SHA = "1111111111111111111111111111111111111111";

type Finding = {
  axis: "standards" | "spec";
  title: string;
  path: string;
  line: number;
  body: string;
  inline: boolean;
};

const aFinding: Finding = {
  axis: "spec",
  title: "The ticket asks for a second stop",
  path: "src/stop.ts",
  line: 12,
  body: "Which of the two stops comes first?\nSay, and the next review applies it.",
  inline: true,
};

const threadOf = (finding: Finding) =>
  `https://github.com/owner/repo/pull/7#discussion_r${finding.line}`;

const aReviewJob = (findings: Finding[], door: DoorAnswers): string => {
  const dir = mkdtempSync(join(tmpdir(), "review-tell-"));
  mkdirSync(join(dir, "tmp"));
  const inline = findings.filter(({ inline }) => inline);
  writeFileSync(
    join(dir, "review-comments.json"),
    JSON.stringify({ comments: inline })
  );
  writeFileSync(join(dir, "review-left.json"), JSON.stringify(findings));
  writeFileSync(
    join(dir, "threads.json"),
    JSON.stringify(
      inline.map((finding) => ({ ...finding, html_url: threadOf(finding) }))
    )
  );
  writeExecutable(
    join(dir, "gh"),
    `#!/bin/bash
case "$*" in
${answersTheDoor(dir, 7, door)}
  "api --method POST repos/owner/repo/pulls/7/reviews --input "*) ;;
  "api --paginate repos/owner/repo/pulls/7/comments?per_page=100") cat "${dir}/threads.json" ;;
  "api --method POST repos/owner/repo/statuses/"*) ;;
  "${addLabel("owner/repo", 7, "agent:blocked")}") ;;
  *) echo "unexpected gh $*" >&2; exit 1 ;;
esac
`
  );
  putGithubWriteOnPath(dir);
  return dir;
};

const runTheStep = (
  dir: string,
  step: string,
  env: Record<string, string> = {}
) => {
  const script = stepScript("agent-review.yml", "review", step).replaceAll(
    "/tmp/",
    `${dir}/tmp/`
  );
  const { status, stderr } = spawnSync("bash", ["-c", script], {
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      RUNNER_TEMP: dir,
      GH_REPO: "owner/repo",
      GH_TOKEN: "factory-pat",
      PR_NUMBER: "7",
      BASE_REF: "main",
      BRANCH: "agent/issue-7",
      FALLBACK_BRANCH: "agent/issue-7-99",
      HEAD_SHA,
      RUN_URL,
      TARGET: "7",
      ...env,
    },
  });
  expect(stderr).not.toContain("unexpected gh");
  expect(status).toBe(0);
};

const publishTheStatus = (dir: string) => {
  writeFileSync(
    join(dir, "review-status.json"),
    JSON.stringify({ state: "success", description: "The verdict." })
  );
  runTheStep(dir, "Publish the verdict as the agent-review status", {
    PUSH: "",
    FALLBACK: "",
    CHECK: "success",
    DOCS_ONLY: "false",
    CLOSED: "false",
  });
};

const markBlocked = (dir: string, env: Record<string, string>) =>
  runTheStep(dir, "Mark blocked on failure or a rejected push", {
    REVIEW: "success",
    CHECK: "success",
    SLOT: "success",
    FALLBACK: "",
    FALLBACK_URL: "",
    ATTEMPT: "1",
    ...env,
  });

const aReviewRun = (findings: Finding[] = [], door: DoorAnswers = twoWay) => {
  const dir = aReviewJob(findings, door);
  return {
    postTheInlineComments: () => runTheStep(dir, "Post the inline comments"),
    publishTheStatus: () => publishTheStatus(dir),
    markBlocked: (env: Record<string, string>) => markBlocked(dir, env),
    tell: (author: Author = aPerson, state = "open") =>
      tellThePerson({
        workflow: "agent-review.yml",
        filesUnderTmp: asArtifacts({ "7": stopsOf(dir) }),
        author,
        state,
      }),
  };
};

const oneWay = { ...twoWay, body: withDoor("one-way") };

describe("the review tells the person a pull request waits for", () => {
  it("names each finding left, its question, its thread and how to answer", () => {
    const outside = { ...aFinding, title: "Outside the diff", inline: false };
    const run = aReviewRun([aFinding, outside]);
    run.postTheInlineComments();

    const { status, told } = run.tell();

    expect(status).toBe(0);
    expect(told).toHaveLength(1);
    const { pr, token, body } = told[0] ?? { pr: "", token: "", body: "" };
    expect([pr, token]).toEqual(["7", ACTIONS_TOKEN]);
    expect(body).toContain("2 findings");
    expect(body).toContain(aFinding.title);
    expect(body).toContain("  > Which of the two stops comes first?");
    expect(body).toContain(`[its thread](${threadOf(aFinding)})`);
    expect(body).toContain("`agent:review`");
    expect(body).toContain("`agent:accept`");
    expect(body).toMatch(
      /Outside the diff\*\*, at `src\/stop.ts:12`, in the verdict/
    );
  });

  it("says why a person merges it, and the command", () => {
    const run = aReviewRun([], oneWay);
    run.postTheInlineComments();
    run.publishTheStatus();

    const { told } = run.tell();

    expect(told).toHaveLength(1);
    expect(told[0]?.body).toContain("Door line reads `one-way`");
    expect(told[0]?.body).toContain("gh pr merge 7");
  });

  it("says what blocked it, links the logs and says what to do next", () => {
    const run = aReviewRun();
    run.postTheInlineComments();
    run.markBlocked({ CHECK: "failure" });

    const { told } = run.tell();

    expect(told).toHaveLength(1);
    expect(told[0]?.body).toContain("`npm run check` failed after the review");
    expect(told[0]?.body).toContain(`(${RUN_URL})`);
    expect(told[0]?.body).toContain("Re-add `agent:review` to retry.");
  });
});

describe("the review tells the person once per run that stops", () => {
  it("names both stops of a run in one comment", () => {
    const run = aReviewRun([aFinding]);
    run.postTheInlineComments();
    run.markBlocked({ CHECK: "failure" });

    const { told } = run.tell();

    expect(told).toHaveLength(1);
    expect(told[0]?.body).toContain(aFinding.title);
    expect(told[0]?.body).toContain("**It is blocked:**");
  });

  it("tells nobody when a review passes on a two-way door", () => {
    const run = aReviewRun();
    run.postTheInlineComments();
    run.publishTheStatus();

    expect(run.tell().told).toEqual([]);
  });

  it("tells again when a second review stops while merge:by-hand is on", () => {
    const reviews = [aReviewRun([], oneWay), aReviewRun([], oneWay)];

    const told = reviews.flatMap((run) => {
      run.postTheInlineComments();
      run.publishTheStatus();
      return run.tell().told;
    });

    expect(told.map(({ pr }) => pr)).toEqual(["7", "7"]);
  });

  it("tells nobody of a setup that fails at attempt 1, which re-runs on its own", () => {
    const first = aReviewRun();
    first.markBlocked({ SLOT: "skipped", ATTEMPT: "1" });
    const second = aReviewRun();
    second.markBlocked({ SLOT: "skipped", ATTEMPT: "2" });

    expect(first.tell().told).toEqual([]);
    expect(second.tell().told[0]?.body).toContain("setup failed again");
  });

  it("tells nobody once the pull request is closed", () => {
    const run = aReviewRun([aFinding]);
    run.postTheInlineComments();

    expect(run.tell(aPerson, "closed").told).toEqual([]);
  });
});

describe("the one mention of the comment", () => {
  const withAMention = {
    ...aFinding,
    body: `Ask ${AT}someone-else, or ${AT}owner/team, which comes first.`,
  };

  it("is the author's, never one a finding holds", () => {
    const run = aReviewRun([withAMention]);
    run.postTheInlineComments();

    const body = run.tell().told[0]?.body ?? "";

    expect(mentionsIn(body)).toEqual([aPerson.login]);
    expect(body.startsWith(`${AT}${aPerson.login},`)).toBe(true);
    expect(body).toContain("someone-else");
  });

  it("is nobody's when the author is a bot", () => {
    const run = aReviewRun([withAMention]);
    run.postTheInlineComments();

    const body = run.tell(aBot).told[0]?.body ?? "";

    expect(mentionsIn(body)).toEqual([]);
  });
});

describe("the comment that tells", () => {
  it("never reads as a verdict, which agent-relaunch-blocked-reviews.yml matches on", () => {
    const run = aReviewRun([aFinding]);
    run.postTheInlineComments();

    const body = run.tell().told[0]?.body ?? "";

    expect(body).not.toBe("");
    expect(body).not.toContain("Reviewed by the review workflow");
  });
});
