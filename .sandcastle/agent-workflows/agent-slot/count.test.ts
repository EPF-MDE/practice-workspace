import { describe, expect, it } from "vitest";
import { countSlots, type Get } from "./count";
import { SLOT_STEP } from "./slots";
import { type Clock, waitForASlot } from "./wait-for-a-slot";

const job = (run: number, runner: string, slot: "waiting" | "passed") => ({
  id: run * 10,
  run_id: run,
  status: "in_progress",
  runner_name: runner,
  steps: [
    {
      name: SLOT_STEP,
      status: slot === "waiting" ? "in_progress" : "completed",
      conclusion: slot === "waiting" ? null : "success",
      started_at: "2026-12-09T14:42:55Z",
    },
  ],
});

const github = (
  listed: { id: number; path: string }[],
  jobs: Record<number, ReturnType<typeof job>[]>
): Get & { asked: string[] } => {
  const asked: string[] = [];
  const get = async (path: string) => {
    asked.push(path);
    if (path.startsWith("actions/runs?")) return { workflow_runs: listed };
    const run = Number(/^actions\/runs\/(\d+)\/jobs/.exec(path)?.[1]);
    return { jobs: jobs[run] ?? [] };
  };
  return Object.assign(get, { asked });
};

const fakeClock = (): Clock => {
  let now = 0;
  return {
    now: () => now,
    sleep: async (ms) => {
      now += ms;
    },
  };
};

const review = (run: number) => ({
  id: run,
  path: ".github/workflows/agent-review.yml",
});

describe("counting the agent slots", () => {
  it("sees its own run when GitHub's in-progress list leaves it out, and starts when a slot is free", async () => {
    const get = github([review(2)], {
      1: [job(1, "runner-1", "waiting")],
      2: [job(2, "runner-2", "passed")],
    });

    const outcome = await waitForASlot({
      read: () => countSlots(get, 1),
      me: { run: 1, runner: "runner-1" },
      clock: fakeClock(),
      log: () => {},
    });

    expect(outcome).toBe("start");
  });

  it("counts the slots of the agent runs GitHub lists, and of no other workflow", async () => {
    const get = github(
      [review(1), review(2), { id: 3, path: ".github/workflows/ci.yml" }],
      {
        1: [job(1, "runner-1", "waiting")],
        2: [job(2, "runner-2", "passed")],
        3: [job(3, "runner-3", "passed")],
      }
    );

    expect(await countSlots(get, 1)).toEqual({
      taken: 1,
      waiting: [
        { job: 10, run: 1, runner: "runner-1", since: "2026-12-09T14:42:55Z" },
      ],
    });
  });
});
