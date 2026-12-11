import { describe, expect, it } from "vitest";
import { everyJob } from "../shared/step-script";
import { SLOT_STEP } from "./slots";

const WAIT = "npx tsx .sandcastle/agent-workflows/agent-slot/wait.ts";

const agentJobs = everyJob()
  .map(({ where, steps }) => ({
    where,
    steps,
    agent: steps.findIndex(
      ({ env }) => env !== undefined && "CLAUDE_CODE_OAUTH_TOKEN" in env
    ),
  }))
  .filter(({ agent }) => agent !== -1);

describe("every agent job waits for an agent slot", () => {
  it("finds the agent jobs", () => {
    expect(agentJobs.length).toBeGreaterThanOrEqual(6);
  });

  it.each(agentJobs)(
    "$where waits, under the step name the slots count, before its agent",
    ({ steps, agent }) => {
      const wait = steps.findIndex(({ name }) => name === SLOT_STEP);

      expect(wait).toBeGreaterThan(-1);
      expect(wait).toBeLessThan(agent);
      expect(steps[wait]?.run).toBe(WAIT);
      expect(steps[wait]?.env?.["AGENT_SLOTS"]).toBe("${{ vars.AGENT_SLOTS }}");
    }
  );
});
