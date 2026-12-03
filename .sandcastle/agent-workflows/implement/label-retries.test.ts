import { describe, expect, it } from "vitest";
import { RETRIED, runWithAFlakyLabel } from "../shared/flaky-label";
import { stepScript } from "../shared/step-script";

const step = (name: string) =>
  stepScript("agent-implement.yml", "implement", name);

const steps: { name: string; call: string; env: Record<string, string> }[] = [
  {
    name: "Transition labels",
    call: "issue edit 42 --add-label agent:in-progress",
    env: { ISSUE_NUMBER: "42" },
  },
  {
    name: "Hand the pull request to the reviewer",
    call: "pr edit https://pr --add-label agent:review",
    env: { PR_URL: "https://pr" },
  },
];

describe.each(steps)(
  "the implement run's $name step",
  ({ name, call, env }) => {
    const run = (failures: number) =>
      runWithAFlakyLabel({
        stepScript: step(name),
        flakyCall: call,
        failuresBeforeItWorks: failures,
        env,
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
