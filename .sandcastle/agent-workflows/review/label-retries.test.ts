import { describe } from "vitest";
import { itRetriesTheLabel, runWithAFlakyLabel } from "../shared/flaky-label";
import { stepScript } from "../shared/step-script";

const run = (failures: number) =>
  runWithAFlakyLabel({
    stepScript: stepScript("agent-review.yml", "review", "Transition labels"),
    flakyCall: "pr edit 7 --add-label agent:in-progress",
    failuresBeforeItWorks: failures,
    env: { PR_NUMBER: "7" },
  });

describe("the review run's Transition labels step", () => {
  itRetriesTheLabel(run);
});
