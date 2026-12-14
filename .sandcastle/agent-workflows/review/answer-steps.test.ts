import {
  mkdirSync,
  mkdtempSync,
  readFileSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { parse } from "yaml";
import { describeWhereBashRunsTheStep } from "../shared/bash-version";
import {
  addLabel,
  putGithubWriteOnPath,
  removeLabel,
} from "../shared/fake-github-write";
import { expandFor, holdsFor, replayJob } from "../shared/replay-job";
import { writeExecutable } from "../shared/test-shell";
import { answer, appliedBy, type Comment, finding, SHA } from "./fake-threads";

const REPOSITORY = join(import.meta.dirname, "../../..");
const applied = (comments: Comment[], thread: number, id: number) =>
  appliedBy(comments, { thread, id, commit: SHA });

const aRunner = (comments: Comment[], labels: string[]) => {
  const dir = mkdtempSync(join(tmpdir(), "answer-steps-"));
  mkdirSync(join(dir, "tmp"));
  symlinkSync(REPOSITORY, join(dir, "checkout"));
  writeFileSync(join(dir, "calls"), "");
  writeFileSync(join(dir, "comments.json"), JSON.stringify(comments));
  writeExecutable(
    join(dir, "gh"),
    `#!/bin/bash
echo "gh $*" >> "${dir}/calls"
case "$*" in
  "pr view 7 --json labels --jq .labels[].name") printf '%s\\n' ${labels.map((l) => `"${l}"`).join(" ")} ;;
  "api user --jq .login") echo factory ;;
  "api --paginate repos/R/pulls/7/comments?per_page=100") cat "${dir}/comments.json" ;;
  "api --paginate repos/R/collaborators?per_page=100 --jq "*) echo writer ;;
  "api --method POST repos/R/issues/7/labels "*) ;;
  "api --method DELETE repos/R/issues/7/labels/"*) ;;
  *) echo "unexpected gh $*" >&2; exit 1 ;;
esac
`
  );
  writeExecutable(join(dir, "npm"), "#!/bin/bash\nexit 0\n");
  putGithubWriteOnPath(dir);
  const env = {
    PATH: `${dir}:${process.env.PATH}`,
    RUNNER_TEMP: dir,
    GH_REPO: "R",
    PR_NUMBER: "7",
    PR_AUTHOR: "author",
  };
  const labelCalls = () =>
    readFileSync(join(dir, "calls"), "utf8")
      .split("\n")
      .filter((call) => call.includes("/labels"))
      .map((call) => call.replace(/^gh /, ""));
  return { dir, env, labelCalls };
};

const anAnswerRun = (
  comments: Comment[],
  commentId: number,
  labels: string[] = []
) => {
  const { dir, env, labelCalls } = aRunner(comments, labels);
  replayJob({
    file: "agent-answer.yml",
    job: "ask",
    from: "Read the threads",
    dir,
    env: { ...env, COMMENT_ID: String(commentId) },
    context: { failed: false, github: {}, runner: { temp: dir }, steps: {} },
  });
  return labelCalls();
};

const ASKS = [addLabel("R", 7, "agent:review")];

describeWhereBashRunsTheStep("agent-answer.yml, on a reply", () => {
  it("adds agent:review on the last answer", () => {
    const calls = anAnswerRun(
      [finding(1), finding(2), answer(3, 1), answer(4, 2, "writer")],
      4
    );

    expect(calls).toEqual(ASKS);
  });

  it("adds nothing on an answer that leaves another thread open", () => {
    expect(anAnswerRun([finding(1), finding(2), answer(3, 1)], 3)).toEqual([]);
  });

  const answered = [finding(1), finding(2), answer(3, 1), answer(4, 2)];

  it("adds nothing on the review's applied reply", () => {
    const withApplied = [...answered, applied(answered, 1, 5)];

    expect(anAnswerRun(withApplied, 5)).toEqual([]);
  });

  it("adds nothing on a new finding", () => {
    expect(anAnswerRun([...answered, finding(6)], 6)).toEqual([]);
  });

  it("adds nothing on a stranger's reply", () => {
    expect(anAnswerRun([finding(1), answer(2, 1, "stranger")], 2)).toEqual([]);
  });

  it("adds nothing, and reads no thread, when agent:review is already on", () => {
    const calls = anAnswerRun([finding(1), answer(2, 1)], 2, ["agent:review"]);

    expect(calls).toEqual([]);
  });
});

const aReviewEnding = (read: Comment[], now: Comment[]) => {
  const { dir, env, labelCalls } = aRunner(now, []);
  writeFileSync(
    join(dir, "tmp/review-thread-comments.json"),
    JSON.stringify(read)
  );
  writeFileSync(join(dir, "tmp/review-reviewer.txt"), "factory\n");
  writeFileSync(join(dir, "tmp/review-writers.json"), '["writer"]');
  replayJob({
    file: "agent-review.yml",
    job: "review",
    from: "Read the threads again",
    dir,
    env,
    context: {
      failed: false,
      github: { event: { pull_request: { number: 7 } }, run_attempt: 1 },
      runner: { temp: dir },
      steps: {
        review: { outcome: "success", outputs: {} },
        open: { outcome: "success", outputs: { closed: "false" } },
      },
    },
  });
  return labelCalls().filter(
    (call) => call.includes("agent%3Areview") || call.includes("agent:review")
  );
};

describeWhereBashRunsTheStep("agent-review.yml, after its verdict", () => {
  it("asks again for a review when an answer came that it did not read", () => {
    const read = [finding(1), finding(2), answer(3, 1)];

    expect(aReviewEnding(read, [...read, answer(4, 2)])).toEqual([
      removeLabel("R", 7, "agent:review"),
      addLabel("R", 7, "agent:review"),
    ]);
  });

  it("asks again when an answer replaced the one it was applying", () => {
    const read = [finding(1), answer(2, 1)];
    const now = [...read, answer(3, 1), applied(read, 1, 4)];

    expect(aReviewEnding(read, now)).toHaveLength(2);
  });

  it("asks for nothing when it read every answer", () => {
    const read = [finding(1), answer(2, 1)];

    expect(aReviewEnding(read, [...read, applied(read, 1, 3)])).toEqual([]);
  });
});

describe("agent-answer.yml's runs", () => {
  const workflow = parse(
    readFileSync(join(REPOSITORY, ".github/workflows/agent-answer.yml"), "utf8")
  ) as {
    concurrency: { group: string; "cancel-in-progress": boolean };
    jobs: { ask: { if: string } };
  };
  const onComment = ({
    pr = 7,
    replyTo = 1 as number | null,
    state = "open",
    from = "o/r",
  } = {}) => ({
    repository: "o/r",
    event: {
      comment: { id: 9, in_reply_to_id: replyTo },
      pull_request: { number: pr, state, head: { repo: { full_name: from } } },
    },
  });
  const runs = (github: Record<string, unknown>) =>
    holdsFor(workflow.jobs.ask.if, github);
  const group = (github: Record<string, unknown>) =>
    expandFor(workflow.concurrency.group, github);

  it("run one at a time per pull request, never cancelled, so answers sent at once ask once", () => {
    expect(group(onComment())).toBe(group(onComment({ replyTo: 2 })));
    expect(group(onComment())).not.toBe(group(onComment({ pr: 8 })));
    expect(workflow.concurrency["cancel-in-progress"]).toBe(false);
  });

  it("start only on a reply, on an open pull request of this repository", () => {
    expect(runs(onComment())).toBe(true);
    expect(runs(onComment({ replyTo: null }))).toBe(false);
    expect(runs(onComment({ state: "closed" }))).toBe(false);
    expect(runs(onComment({ from: "fork/r" }))).toBe(false);
  });
});
