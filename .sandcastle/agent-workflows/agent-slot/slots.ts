import { z } from "zod";

export const DEFAULT_AGENT_SLOTS = 2;
export const SLOT_STEP = "Wait for an agent slot";

export const FIRST_IN_LINE = [
  "Agent — Review A Pull Request",
  "Agent — Rebase The Pull Requests That Conflict",
];

export type Cap = { slots: number; warning: string | null };

export const capOf = (variable: string | undefined): Cap => {
  if (variable === undefined || variable.trim() === "") {
    return { slots: DEFAULT_AGENT_SLOTS, warning: null };
  }
  const slots = /^\d+$/.test(variable.trim()) ? Number(variable) : NaN;
  return Number.isSafeInteger(slots) && slots > 0
    ? { slots, warning: null }
    : {
        slots: DEFAULT_AGENT_SLOTS,
        warning: `::warning::The repository variable AGENT_SLOTS is ${JSON.stringify(variable)}, not a positive whole number: this job counts ${DEFAULT_AGENT_SLOTS} agent slots instead.`,
      };
};

const Step = z.object({
  name: z.string(),
  status: z.string(),
  conclusion: z.string().nullable().optional(),
  started_at: z.string().nullable().optional(),
});

export const JobsPage = z.object({
  jobs: z.array(
    z.object({
      id: z.number(),
      run_id: z.number(),
      status: z.string(),
      runner_name: z.string().nullable().optional(),
      workflow_name: z.string().nullable().optional(),
      steps: z.array(Step).optional(),
    })
  ),
});

export type Waiting = {
  job: number;
  run: number;
  runner: string | null;
  firstInLine: boolean;
  since: string;
};

export type Slots = { taken: number; waiting: Waiting[] };

export const slotsOf = (pages: z.infer<typeof JobsPage>[]): Slots => {
  let taken = 0;
  const waiting: Waiting[] = [];
  for (const job of pages.flatMap(({ jobs }) => jobs)) {
    const step = job.steps?.find(({ name }) => name === SLOT_STEP);
    if (job.status !== "in_progress" || step === undefined) continue;
    if (step.status === "completed" && step.conclusion === "success") {
      taken += 1;
    }
    if (step.status === "in_progress" && step.started_at) {
      waiting.push({
        job: job.id,
        run: job.run_id,
        runner: job.runner_name ?? null,
        firstInLine: FIRST_IN_LINE.includes(job.workflow_name ?? ""),
        since: step.started_at,
      });
    }
  }
  return { taken, waiting };
};

const waitedLonger = (a: Waiting, b: Waiting): boolean =>
  a.since < b.since || (a.since === b.since && a.job < b.job);

const goesBefore = (a: Waiting, b: Waiting): boolean =>
  a.firstInLine === b.firstInLine ? waitedLonger(a, b) : a.firstInLine;

export type ThisJob = { run: number; runner: string };

export type Turn =
  | { kind: "start" }
  | { kind: "wait"; taken: number; ahead: number }
  | { kind: "unseen" };

export const turnOf = (slots: Slots, me: ThisJob, cap: number): Turn => {
  const mine = slots.waiting.find(
    ({ run, runner }) => run === me.run && runner === me.runner
  );
  if (mine === undefined) return { kind: "unseen" };
  const before = slots.waiting.filter((other) =>
    goesBefore(other, mine)
  ).length;
  return slots.taken + before < cap
    ? { kind: "start" }
    : { kind: "wait", taken: slots.taken, ahead: before };
};
