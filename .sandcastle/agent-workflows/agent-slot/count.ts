import { z } from "zod";
import { JobsPage, type Slots, slotsOf } from "./slots";

const AGENT_WORKFLOWS = ".github/workflows/agent-";
const PER_PAGE = 100;

const RunsPage = z.object({
  workflow_runs: z.array(z.object({ id: z.number(), path: z.string() })),
});

export type Get = (path: string) => Promise<unknown>;

const agentRunsInProgress = async (get: Get): Promise<number[]> => {
  const runs: number[] = [];
  for (let page = 1; ; page += 1) {
    const { workflow_runs } = RunsPage.parse(
      await get(
        `actions/runs?status=in_progress&per_page=${PER_PAGE}&page=${page}`
      )
    );
    runs.push(
      ...workflow_runs
        .filter(({ path }) => path.startsWith(AGENT_WORKFLOWS))
        .map(({ id }) => id)
    );
    if (workflow_runs.length < PER_PAGE) return runs;
  }
};

export const countSlots = async (get: Get, myRun: number): Promise<Slots> => {
  const runs = new Set([myRun, ...(await agentRunsInProgress(get))]);
  const pages = await Promise.all(
    [...runs].map(async (run) =>
      JobsPage.parse(
        await get(`actions/runs/${run}/jobs?filter=latest&per_page=${PER_PAGE}`)
      )
    )
  );
  return slotsOf(pages);
};
