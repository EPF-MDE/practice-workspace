import { describe, expect, it } from "vitest";
import { RETRIED, runWithAFlakyLabel } from "../shared/flaky-label";
import { stepScript } from "../shared/step-script";

const screenshotSoBash32SeesAttachBound = { "evidence/7-a.png": "" };

const plan = (entry: Record<string, unknown>) => ({
  ...screenshotSoBash32SeesAttachBound,
  "plan.json": JSON.stringify({
    issues: [{ number: 7, comment: "Findings.", ...entry }],
  }),
});

type Step = {
  job: string;
  name: string;
  call: string;
  sleepsForLabelsThatLandTogether?: string[];
  answers?: Record<string, string>;
  files?: Record<string, string>;
};

const steps: Step[] = [
  {
    job: "explore",
    name: "List the batch",
    call: "issue edit 42 --add-label agent:in-progress",
    sleepsForLabelsThatLandTogether: ["sleep 5"],
    answers: {
      "issue list --state open --label agent:explore": JSON.stringify([
        { number: 42, title: "T", body: "B", createdAt: "x", comments: [] },
      ]),
      "issue list --state open --limit 500": "[]",
      "pr list": "[]",
    },
  },
  {
    job: "apply",
    name: "Apply the plan",
    call: "issue edit 7 --remove-label agent:in-progress",
    files: plan({ tag: "easy-call", duplicate_of: 3 }),
  },
  {
    job: "apply",
    name: "Apply the plan",
    call: "issue edit 7 --remove-label agent:in-progress --add-label agent:implement",
    files: plan({ tag: "easy-call" }),
  },
  {
    job: "apply",
    name: "Apply the plan",
    call: "issue edit 7 --remove-label agent:in-progress --add-label agent:blocked-by-ticket",
    files: plan({ tag: "blocked", blocked_by: [] }),
  },
  {
    job: "apply",
    name: "Apply the plan",
    call: "issue edit 7 --remove-label agent:blocked-by-ticket --add-label agent:explore",
    files: plan({ tag: "blocked", blocked_by: [] }),
  },
  {
    job: "apply",
    name: "Apply the plan",
    call: "issue edit 7 --remove-label agent:in-progress --add-label needs-a-human",
    files: plan({ tag: "needs-a-human" }),
  },
  {
    job: "unblock",
    name: "Send the issues it blocked back to explore",
    call: "issue edit 7 --remove-label agent:blocked-by-ticket --add-label agent:explore",
    answers: { "api --paginate repos/R/issues/3/dependencies/blocking": "7" },
  },
];

describe.each(steps)(
  "the explore run's $name step, on $call",
  ({
    job,
    name,
    call,
    sleepsForLabelsThatLandTogether = [],
    answers,
    files,
  }) => {
    const run = (failures: number) =>
      runWithAFlakyLabel({
        stepScript: stepScript("agent-explore.yml", job, name),
        flakyCall: call,
        failuresBeforeItWorks: failures,
        env: { CLOSED: "3", OPEN: "[]" },
        ghPrintsByStartOfArguments: answers,
        filesUnderTmp: files,
      });
    const after = (expected: typeof RETRIED.answeredAtOnce) => ({
      ...expected,
      sleeps: [...sleepsForLabelsThatLandTogether, ...expected.sleeps],
    });

    it("labels once when GitHub answers", () => {
      expect(run(0)).toEqual(after(RETRIED.answeredAtOnce));
    });

    it("tries again after a failure GitHub recovers from", () => {
      expect(run(2)).toEqual(after(RETRIED.recoveredOnTheThirdTry));
    });

    it("fails the run after three failed tries", () => {
      expect(run(3)).toEqual(after(RETRIED.failedThreeTimes));
    });
  }
);
