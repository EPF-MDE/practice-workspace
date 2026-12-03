import { describe } from "vitest";
import { itRetriesTheLabel, runWithAFlakyLabel } from "../shared/flaky-label";
import { stepScript } from "../shared/step-script";

const stepOfARunThatCouldNotShip = (name: string) =>
  stepScript("agent-implement-spec.yml", "implement", name)
    .replaceAll("${{ steps.ship.outputs.shipped }}", "")
    .replaceAll("${{ job.status }}", "failure");

const steps = [
  {
    name: "Claim the ticket",
    call: "issue edit 9 --remove-label agent:queued --add-label agent:in-progress",
  },
  {
    name: "Hand the pull request to the reviewer",
    call: "pr edit agent/spec-1-ticket-9-5 --add-label agent:review",
  },
  {
    name: "Leave the ticket to its pull request, or park it",
    call: "issue edit 9 --add-label agent:blocked",
  },
];

describe.each(steps)("the spec run's $name step", ({ name, call }) => {
  const run = (failures: number) =>
    runWithAFlakyLabel({
      stepScript: stepOfARunThatCouldNotShip(name),
      flakyCall: call,
      failuresBeforeItWorks: failures,
      env: { TICKET: "9", BRANCH: "agent/spec-1-ticket-9-5" },
    });

  itRetriesTheLabel(run);
});
