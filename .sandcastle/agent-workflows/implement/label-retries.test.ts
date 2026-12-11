import { describe } from "vitest";
import { addLabel } from "../shared/fake-github-write";
import { itRetriesTheLabel, runWithAFlakyLabel } from "../shared/flaky-label";
import { stepScript } from "../shared/step-script";

const step = (name: string) =>
  stepScript("agent-implement.yml", "implement", name);

const steps: { name: string; call: string; env: Record<string, string> }[] = [
  {
    name: "Transition labels",
    call: addLabel("R", 42, "agent:in-progress"),
    env: { ISSUE_NUMBER: "42" },
  },
  {
    name: "Hand the pull request to the reviewer",
    call: addLabel("R", 8, "agent:review"),
    env: { PR_URL: "https://github.com/R/pull/8" },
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

    itRetriesTheLabel(run);
  }
);
