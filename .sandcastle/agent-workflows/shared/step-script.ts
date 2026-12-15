import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { parse } from "yaml";

type Step = {
  id?: string;
  name?: string;
  if?: string;
  uses?: string;
  with?: Record<string, unknown>;
  run?: string;
  env?: Record<string, unknown>;
};
type Workflow = {
  name: string;
  on: { push?: { paths?: string[] } };
  jobs: Record<string, { steps?: Step[] }>;
};

const WORKFLOWS = join(import.meta.dirname, "../../../.github/workflows");

const workflow = (file: string): Workflow =>
  parse(readFileSync(join(WORKFLOWS, file), "utf8")) as Workflow;

export const jobSteps = (file: string, job: string): Step[] => {
  const steps = workflow(file).jobs[job]?.steps;
  if (steps === undefined) {
    throw new Error(`${file} has no job "${job}".`);
  }
  return steps;
};

export const stepScript = (file: string, job: string, step: string): string => {
  const run = jobSteps(file, job).find(({ name }) => name === step)?.run;
  if (run === undefined) {
    throw new Error(`${file} has no step "${step}" in job "${job}".`);
  }
  return run;
};

export const pushPaths = (file: string): string[] =>
  workflow(file).on.push?.paths ?? [];

export const workflowName = (file: string): string => workflow(file).name;

export const everyJob = (): { where: string; steps: Step[] }[] =>
  readdirSync(WORKFLOWS)
    .filter((file) => file.endsWith(".yml"))
    .flatMap((file) =>
      Object.entries(workflow(file).jobs).map(([job, { steps = [] }]) => ({
        where: `${file}, job ${job}`,
        steps,
      }))
    );
