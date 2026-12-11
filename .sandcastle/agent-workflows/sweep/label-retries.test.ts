import { describe } from "vitest";
import { itRetriesTheLabel, runWithAFlakyLabel } from "../shared/flaky-label";
import { stepScript } from "../shared/step-script";

const run = (failures: number) =>
  runWithAFlakyLabel({
    stepScript: stepScript(
      "agent-sweep.yml",
      "sweep",
      "Mark the stuck items blocked"
    ),
    flakyCall: "api repos/R/issues/7/labels -f labels[]=agent:blocked",
    failuresBeforeItWorks: failures,
    filesUnderTmp: {
      "stuck.json": JSON.stringify([{ number: 7, comment: "Re-add it." }]),
    },
  });

describe("the sweep's Mark the stuck items blocked step", () => {
  itRetriesTheLabel(run);
});
