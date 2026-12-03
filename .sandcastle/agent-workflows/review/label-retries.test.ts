import { describe, expect, it } from "vitest";
import { RETRIED, runWithAFlakyLabel } from "../shared/flaky-label";
import { stepScript } from "../shared/step-script";

const run = (failures: number) =>
  runWithAFlakyLabel({
    stepScript: stepScript("agent-review.yml", "review", "Transition labels"),
    flakyCall: "pr edit 7 --add-label agent:in-progress",
    failuresBeforeItWorks: failures,
    env: { PR_NUMBER: "7" },
  });

describe("the review run's Transition labels step", () => {
  it("labels once when GitHub answers", () => {
    expect(run(0)).toEqual(RETRIED.answeredAtOnce);
  });

  it("tries again after a failure GitHub recovers from", () => {
    expect(run(2)).toEqual(RETRIED.recoveredOnTheThirdTry);
  });

  it("fails the run after three failed tries", () => {
    expect(run(3)).toEqual(RETRIED.failedThreeTimes);
  });
});
