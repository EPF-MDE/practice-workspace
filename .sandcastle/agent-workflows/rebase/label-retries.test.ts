import { describe } from "vitest";
import { addLabel, removeLabel } from "../shared/fake-github-write";
import { itRetriesTheLabel, runWithAFlakyLabel } from "../shared/flaky-label";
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
    call: addLabel("R", 7, "agent:in-progress"),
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
    call: addLabel("R", 7, "agent:blocked"),
    env: { OUTCOME: "superseded", BASE_REF: "main", MARKER: "<!-- m -->" },
    answers: {
      "issue list": "[]",
      "issue create": "https://issue/1",
      "pr view 7 --json labels": noLabels,
    },
  },
  {
    name: "Hand it to the review",
    call: addLabel("R", 7, "agent:review"),
    env: { REVIEW: "review" },
    answers: {
      "pr view 7 --json mergeable": JSON.stringify({ mergeable: "MERGEABLE" }),
      "pr view 7 --json labels": noLabels,
    },
  },
  {
    name: "Hand it to the review",
    call: removeLabel("R", 7, "agent:review"),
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

    itRetriesTheLabel(run);
  }
);
