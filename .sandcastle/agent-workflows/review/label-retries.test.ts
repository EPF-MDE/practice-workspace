import { describe, expect, it } from "vitest";
import { addLabel } from "../shared/fake-github-write";
import { itRetriesTheLabel, runWithAFlakyLabel } from "../shared/flaky-label";
import { stepScript } from "../shared/step-script";

const run = (failures: number) =>
  runWithAFlakyLabel({
    stepScript: stepScript("agent-review.yml", "review", "Transition labels"),
    flakyCall: addLabel("R", 7, "agent:in-progress"),
    failuresBeforeItWorks: failures,
    env: { PR_NUMBER: "7" },
  });

describe("the review run's Transition labels step", () => {
  itRetriesTheLabel(run);
});

describe("the review run's ask for a re-run of its failed setup", () => {
  const run = (failures: number) =>
    runWithAFlakyLabel({
      stepScript: stepScript(
        "agent-review.yml",
        "review",
        "Ask for a re-run of the failed setup"
      ),
      flakyCall: "workflow run agent-rerun-failed-setup.yml -f run=42",
      failuresBeforeItWorks: failures,
      env: { RUN_ID: "42" },
    });

  it("asks once when GitHub answers", () => {
    expect(run(0)).toEqual({ status: 0, tries: 1, sleeps: [] });
  });

  it("tries again after a failure GitHub recovers from", () => {
    expect(run(2)).toEqual({
      status: 0,
      tries: 3,
      sleeps: ["sleep 5", "sleep 15"],
    });
  });

  it("fails the run once every try failed", () => {
    expect(run(3)).toEqual({
      status: 1,
      tries: 3,
      sleeps: ["sleep 5", "sleep 15"],
    });
  });
});
