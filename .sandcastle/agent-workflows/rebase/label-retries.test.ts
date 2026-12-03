import { describe, expect, it } from "vitest";
import { RETRIED, runWithAFlakyLabel } from "../shared/flaky-label";
import { stepScript } from "../shared/step-script";

const noLabels = JSON.stringify({ labels: [] });
const waitingForReview = JSON.stringify({ labels: [{ name: "agent:review" }] });

type Step = {
  name: string;
  call: string;
  env: Record<string, string>;
  answers: Record<string, string>;
};

const steps: Step[] = [
  {
    name: "Read the pull request and transition labels",
    call: "pr edit 7 --add-label agent:in-progress",
    env: { ISSUE_MARKER: "agent-rebase" },
    answers: {
      "pr view 7 --json": JSON.stringify({
        number: 7,
        title: "T",
        body: "B",
        state: "OPEN",
        isCrossRepository: false,
        labels: [],
        headRefName: "agent/b",
        headRefOid: "a".repeat(40),
        baseRefName: "main",
      }),
    },
  },
  {
    name: "Hand it to a human",
    call: "pr edit 7 --add-label agent:blocked",
    env: { OUTCOME: "superseded", BASE_REF: "main", MARKER: "<!-- m -->" },
    answers: {
      "issue list": "[]",
      "issue create": "https://issue/1",
      "pr view 7 --json labels": noLabels,
    },
  },
  {
    name: "Hand it to the review",
    call: "pr edit 7 --add-label agent:review",
    env: { REVIEW: "review" },
    answers: {
      "pr view 7 --json mergeable": JSON.stringify({ mergeable: "MERGEABLE" }),
      "pr view 7 --json labels": noLabels,
    },
  },
  {
    name: "Hand it to the review",
    call: "pr edit 7 --remove-label agent:review",
    env: { REVIEW: "review" },
    answers: {
      "pr view 7 --json mergeable": JSON.stringify({ mergeable: "MERGEABLE" }),
      "pr view 7 --json labels": waitingForReview,
    },
  },
];

describe.each(steps)(
  "the rebase run's $name step, on $call",
  ({ name, call, env, answers }) => {
    const run = (failures: number) =>
      runWithAFlakyLabel({
        stepScript: stepScript("agent-rebase.yml", "rebase", name),
        flakyCall: call,
        failuresBeforeItWorks: failures,
        env: { PR_NUMBER: "7", ...env },
        ghPrintsByStartOfArguments: answers,
      });

    it("labels once when GitHub answers", () => {
      expect(run(0)).toEqual(RETRIED.answeredAtOnce);
    });

    it("tries again after a failure GitHub recovers from", () => {
      expect(run(2)).toEqual(RETRIED.recoveredOnTheThirdTry);
    });

    it("fails the run after three failed tries", () => {
      expect(run(3)).toEqual(RETRIED.failedThreeTimes);
    });
  }
);
