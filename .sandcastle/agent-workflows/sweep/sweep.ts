import { commentOn } from "./comment";
import {
  AGENT_WORKFLOWS,
  attemptsOn,
  JobsPage,
  namedItemOf,
  namesTheTrigger,
  Run,
  RunsPage,
  type RunWithJobs,
  workflowOf,
} from "./runs";
import { BLOCKED, IN_PROGRESS, type Item, judge, type Verdict } from "./stuck";

export type Get = (path: string) => Promise<unknown>;

export type Outcome = {
  number: number;
  verdict: Verdict;
  comment: string | null;
};

const PER_PAGE = 100;
const QUEUED_AT_MOST_HOURS = 24;

const runsOf = async (
  get: Get,
  file: string,
  since: string
): Promise<Run[]> => {
  const runs: Run[] = [];
  const created = encodeURIComponent(`>=${since}`);
  for (let page = 1; ; page += 1) {
    const { workflow_runs } = RunsPage.parse(
      await get(
        `actions/workflows/${file}/runs?created=${created}&per_page=${PER_PAGE}&page=${page}`
      )
    );
    runs.push(...workflow_runs);
    if (workflow_runs.length < PER_PAGE) return runs;
  }
};

const withJobs = async (get: Get, run: Run): Promise<RunWithJobs> => {
  if (workflowOf(run)?.reach.kind !== "job per pull request") return run;
  const { jobs } = JobsPage.parse(
    await get(`actions/runs/${run.id}/jobs?filter=latest&per_page=${PER_PAGE}`)
  );
  return { ...run, jobs };
};

const mayConcern = (run: Run, numbers: Set<number>): boolean => {
  const reach = workflowOf(run)?.reach.kind;
  if (reach === "job per pull request") return true;
  if (!namesTheTrigger(run)) return false;
  return reach === "batch of issues" || numbers.has(namedItemOf(run) ?? 0);
};

const earliestCreation = (items: Item[], now: Date): string => {
  const earliest = Math.min(
    now.getTime(),
    ...items.map(({ labelledAt }) =>
      labelledAt === null ? now.getTime() : Date.parse(labelledAt)
    )
  );
  return new Date(earliest - QUEUED_AT_MOST_HOURS * 3_600_000).toISOString();
};

const readRuns = async (
  get: Get,
  items: Item[],
  now: Date
): Promise<RunWithJobs[]> => {
  const since = earliestCreation(items, now);
  const numbers = new Set(items.map(({ number }) => number));
  const listed = await Promise.all(
    AGENT_WORKFLOWS.map(({ file }) => runsOf(get, file, since))
  );
  return Promise.all(
    listed
      .flat()
      .filter((run) => mayConcern(run, numbers))
      .map((run) => withJobs(get, run))
  );
};

type Seen = { get: Get; runs: RunWithJobs[]; now: Date };

const confirmed = async (
  item: Item,
  { get, runs, now }: Seen
): Promise<Verdict> => {
  const attempts = attemptsOn(item, runs);
  const verdict = judge(item, attempts, now);
  if (verdict.kind === "leave" || verdict.died === null) return verdict;
  const latest = attempts.reduce((a, b) =>
    Date.parse(b.startedAt) > Date.parse(a.startedAt) ? b : a
  );
  const reread = await Promise.all(
    [...new Set([verdict.died.run, latest.run])].map(async (id) =>
      withJobs(get, Run.parse(await get(`actions/runs/${id}`)))
    )
  );
  const fresh = runs.map(
    (run) => reread.find(({ id }) => id === run.id) ?? run
  );
  return judge(item, attemptsOn(item, fresh), now);
};

export const sweep = async (
  get: Get,
  items: Item[],
  now: Date
): Promise<Outcome[]> => {
  const labelled = items.filter(
    ({ open, labels }) => open && labels.includes(IN_PROGRESS)
  );
  if (labelled.length === 0) return [];
  const runs = await readRuns(get, labelled, now);
  const outcomes: Outcome[] = [];
  for (const item of labelled) {
    const verdict = await confirmed(item, { get, runs, now });
    const comment =
      verdict.kind === "stuck" && !item.labels.includes(BLOCKED)
        ? commentOn(item, verdict.died)
        : null;
    outcomes.push({ number: item.number, verdict, comment });
  }
  return outcomes;
};
