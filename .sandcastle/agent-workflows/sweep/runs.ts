import { z } from "zod";

export type Kind = "pull request" | "issue";

type Reach =
  | { kind: "named"; item: Kind }
  | { kind: "job per pull request" }
  | { kind: "batch of issues" };

export const itemKindOf = (reach: Reach): Kind => {
  switch (reach.kind) {
    case "named":
      return reach.item;
    case "job per pull request":
      return "pull request";
    case "batch of issues":
      return "issue";
  }
};

type AgentWorkflow = { file: string; trigger: string; reach: Reach };

export const AGENT_WORKFLOWS: AgentWorkflow[] = [
  {
    file: "agent-review.yml",
    trigger: "agent:review",
    reach: { kind: "named", item: "pull request" },
  },
  {
    file: "agent-implement.yml",
    trigger: "agent:implement",
    reach: { kind: "named", item: "issue" },
  },
  {
    file: "agent-rebase.yml",
    trigger: "agent:rebase",
    reach: { kind: "job per pull request" },
  },
  {
    file: "agent-explore.yml",
    trigger: "agent:explore",
    reach: { kind: "batch of issues" },
  },
];

export const Job = z.object({
  id: z.number(),
  name: z.string(),
  status: z.string(),
  conclusion: z.string().nullable().optional(),
  started_at: z.string().nullable().optional(),
  completed_at: z.string().nullable().optional(),
});
export type Job = z.infer<typeof Job>;

export const JobsPage = z.object({ jobs: z.array(Job) });

export const Run = z.object({
  id: z.number(),
  path: z.string(),
  display_title: z.string(),
  status: z.string().nullable(),
  conclusion: z.string().nullable().optional(),
  html_url: z.string(),
  run_started_at: z.string().nullable().optional(),
  created_at: z.string(),
  updated_at: z.string(),
});
export type Run = z.infer<typeof Run>;

export const RunsPage = z.object({ workflow_runs: z.array(Run) });

export type RunWithJobs = Run & { jobs?: Job[] };

export type Attempt = {
  run: number;
  url: string;
  trigger: string;
  status: string;
  conclusion: string | null;
  startedAt: string;
  endedAt: string | null;
};

const NAMED = /^(\S+) on #(\d+)\b/;
const REBASE_JOB = /^rebase \((\d+)\)$/;

export const workflowOf = (run: Run): AgentWorkflow | undefined =>
  AGENT_WORKFLOWS.find(({ file }) => run.path.endsWith(`/${file}`));

export const namesTheTrigger = (run: Run): boolean => {
  const workflow = workflowOf(run);
  return NAMED.exec(run.display_title)?.[1] === workflow?.trigger;
};

export const namedItemOf = (run: Run): number | undefined => {
  const number = NAMED.exec(run.display_title)?.[2];
  return number === undefined ? undefined : Number(number);
};

const whole = (run: RunWithJobs, trigger: string): Attempt => ({
  run: run.id,
  url: run.html_url,
  trigger,
  status: run.status ?? "unknown",
  conclusion: run.conclusion ?? null,
  startedAt: run.run_started_at ?? run.created_at,
  endedAt: run.status === "completed" ? run.updated_at : null,
});

const ofJob = (run: RunWithJobs, trigger: string, job: Job): Attempt => ({
  run: run.id,
  url: run.html_url,
  trigger,
  status: job.status,
  conclusion: job.conclusion ?? null,
  startedAt: job.started_at ?? run.run_started_at ?? run.created_at,
  endedAt: job.status === "completed" ? (job.completed_at ?? null) : null,
});

export const attemptsOn = (
  item: { number: number; kind: Kind },
  runs: RunWithJobs[]
): Attempt[] =>
  runs.flatMap((run): Attempt[] => {
    const workflow = workflowOf(run);
    if (workflow === undefined || itemKindOf(workflow.reach) !== item.kind) {
      return [];
    }
    const { reach, trigger } = workflow;
    switch (reach.kind) {
      case "named":
        return namesTheTrigger(run) && namedItemOf(run) === item.number
          ? [whole(run, trigger)]
          : [];
      case "batch of issues":
        return namesTheTrigger(run) ? [whole(run, trigger)] : [];
      case "job per pull request":
        return (run.jobs ?? [])
          .filter(
            ({ name }) => Number(REBASE_JOB.exec(name)?.[1]) === item.number
          )
          .map((job) => ofJob(run, trigger, job));
    }
  });
