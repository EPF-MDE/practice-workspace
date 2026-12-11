import { describe } from "vitest";
import { addLabel } from "../shared/fake-github-write";
import { itRetriesTheLabel, runWithAFlakyLabel } from "../shared/flaky-label";
import { stepScript } from "../shared/step-script";

const stepOfARunThatCouldNotShip = (name: string) =>
  stepScript("agent-implement-spec.yml", "implement", name)
    .replaceAll("${{ steps.ship.outputs.shipped }}", "")
    .replaceAll("${{ job.status }}", "failure");

const steps = [
  {
    name: "Claim the ticket",
    call: addLabel("R", 9, "agent:in-progress"),
  },
  {
    name: "Hand the pull request to the reviewer",
    call: addLabel("R", 8, "agent:review"),
  },
  {
    name: "Leave the ticket to its pull request, or park it",
    call: addLabel("R", 9, "agent:blocked"),
  },
];

describe.each(steps)("the spec run's $name step", ({ name, call }) => {
  const run = (failures: number) =>
    runWithAFlakyLabel({
      stepScript: stepOfARunThatCouldNotShip(name),
      flakyCall: call,
      failuresBeforeItWorks: failures,
      env: {
        TICKET: "9",
        BRANCH: "agent/spec-1-ticket-9-5",
        PR_URL: "https://github.com/R/pull/8",
      },
    });

  itRetriesTheLabel(run);
});
