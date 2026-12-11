import { describe, expect, it } from "vitest";
import { workflowName } from "../shared/step-script";
import { DEFAULT_AGENT_SLOTS, SLOT_STEP, slotsOf, turnOf } from "./slots";

type Workflow =
  | "agent-review.yml"
  | "agent-rebase.yml"
  | "agent-implement.yml"
  | "agent-explore.yml"
  | "agent-implement-spec.yml";

type Job = {
  run: number;
  workflow: Workflow;
  gate: "waiting" | "passed";
  since?: string;
};

const page = ({ run, workflow, gate, since }: Job) => ({
  jobs: [
    {
      id: run * 10,
      run_id: run,
      status: "in_progress",
      runner_name: `runner-${run}`,
      workflow_name: workflowName(workflow),
      steps: [
        {
          name: SLOT_STEP,
          status: gate === "waiting" ? "in_progress" : "completed",
          conclusion: gate === "waiting" ? null : "success",
          started_at: since ?? "2026-12-11T11:00:00Z",
        },
      ],
    },
  ],
});

const turnsOf = (jobs: Job[]) => {
  const slots = slotsOf(jobs.map(page));
  return Object.fromEntries(
    jobs
      .filter(({ gate }) => gate === "waiting")
      .map(({ run }) => [
        run,
        turnOf(slots, { run, runner: `runner-${run}` }, DEFAULT_AGENT_SLOTS)
          .kind,
      ])
  );
};

const holding = (run: number): Job => ({
  run,
  workflow: "agent-implement.yml",
  gate: "passed",
});

const waiting = (run: number, workflow: Workflow, since: string): Job => ({
  run,
  workflow,
  gate: "waiting",
  since,
});

describe("waiting for an agent slot: reviews and rebases go first", () => {
  it("starts a review before an implement job that waited longer, and the implement job at the next free slot", () => {
    const implement = waiting(3, "agent-implement.yml", "2026-12-11T11:00:00Z");
    const review = waiting(4, "agent-review.yml", "2026-12-11T11:05:00Z");

    expect(turnsOf([holding(1), holding(2), implement, review])).toEqual({
      3: "wait",
      4: "wait",
    });
    expect(turnsOf([holding(1), implement, review])).toEqual({
      3: "wait",
      4: "start",
    });
    expect(turnsOf([{ ...review, gate: "passed" }, implement])).toEqual({
      3: "start",
    });
  });

  it.each<[Workflow, Workflow]>([
    ["agent-review.yml", "agent-review.yml"],
    ["agent-implement.yml", "agent-implement.yml"],
    ["agent-review.yml", "agent-rebase.yml"],
    ["agent-implement.yml", "agent-explore.yml"],
    ["agent-implement-spec.yml", "agent-implement.yml"],
  ])(
    "starts a %s job and a %s job in the order they started waiting",
    (earlier, later) => {
      const first = waiting(3, earlier, "2026-12-11T11:00:00Z");
      const second = waiting(4, later, "2026-12-11T11:05:00Z");

      expect(turnsOf([holding(1), first, second])).toEqual({
        3: "start",
        4: "wait",
      });
      expect(turnsOf([holding(1), second, first])).toEqual({
        3: "start",
        4: "wait",
      });
    }
  );

  it.each<Workflow>(["agent-review.yml", "agent-rebase.yml"])(
    "starts a %s job before an explore or implement-spec job that waited longer",
    (workflow) => {
      const jobs = [
        holding(1),
        waiting(3, "agent-explore.yml", "2026-12-11T11:00:00Z"),
        waiting(4, "agent-implement-spec.yml", "2026-12-11T11:01:00Z"),
        waiting(5, workflow, "2026-12-11T11:05:00Z"),
      ];

      expect(turnsOf(jobs)).toEqual({ 3: "wait", 4: "wait", 5: "start" });
    }
  );
});

describe("waiting for an agent slot: a job GitHub names no workflow for", () => {
  it("ranks with implement jobs", () => {
    const review = page(waiting(4, "agent-review.yml", "2026-12-11T11:05:00Z"));
    const named = page(waiting(3, "agent-review.yml", "2026-12-11T11:00:00Z"));
    const unnamed = {
      jobs: named.jobs.map((job) => ({ ...job, workflow_name: null })),
    };
    const slots = slotsOf([page(holding(1)), unnamed, review]);
    const turn = (run: number) =>
      turnOf(slots, { run, runner: `runner-${run}` }, DEFAULT_AGENT_SLOTS).kind;

    expect([turn(3), turn(4)]).toEqual(["wait", "start"]);
  });
});
