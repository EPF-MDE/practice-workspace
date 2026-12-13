import { spawnSync } from "node:child_process";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { jobSteps } from "./step-script";

type StepResult = { outcome: string; outputs: Record<string, string> };

type JobContext = {
  steps: Record<string, StepResult>;
  github: Record<string, unknown>;
  runner?: Record<string, unknown>;
  failed: boolean;
};

const STATUS_CHECK = /\b(success|failure|always|cancelled)\(\)/;

const PATH =
  /\b(steps|github|secrets|job|runner|vars|needs|env)((?:\.[\w-]+)+)/g;

const lookup = (context: JobContext, root: string, path: string): unknown => {
  const keys = path.slice(1).split(".");
  if (root === "job" && keys[0] === "status") {
    return context.failed ? "failure" : "success";
  }
  const roots: Record<string, unknown> = {
    steps: context.steps,
    github: context.github,
    runner: context.runner ?? {},
  };
  const start = roots[root] ?? {};
  const value = keys.reduce<unknown>(
    (at, key) =>
      at !== null && typeof at === "object"
        ? (at as Record<string, unknown>)[key]
        : undefined,
    start
  );
  return value ?? "";
};

const translate = (expression: string): string =>
  expression
    .split(/('[^']*')/)
    .map((part, index) =>
      index % 2 === 1
        ? part
        : part.replace(
            PATH,
            (_all, root, path) => `at(${JSON.stringify([root, path])})`
          )
    )
    .join("");

const evaluate = (expression: string, context: JobContext): unknown =>
  new Function(
    "at",
    "success",
    "failure",
    "always",
    "cancelled",
    `return (${translate(expression)});`
  )(
    ([root, path]: [string, string]) => lookup(context, root, path),
    () => !context.failed,
    () => context.failed,
    () => true,
    () => false
  );

const unwrap = (condition: string) =>
  condition.trim().replace(/^\$\{\{([\s\S]*)\}\}$/, "$1");

const runsStep = (condition: string | undefined, context: JobContext) => {
  const expression = unwrap(condition ?? "success()");
  const full = STATUS_CHECK.test(expression)
    ? expression
    : `success() && (${expression})`;
  return Boolean(evaluate(full, context));
};

const interpolate = (value: unknown, context: JobContext): string =>
  String(value).replace(/\$\{\{([\s\S]*?)\}\}/g, (_all, expression) =>
    String(evaluate(expression, context))
  );

export const holdsFor = (
  condition: string,
  github: Record<string, unknown>
): boolean =>
  Boolean(evaluate(unwrap(condition), { steps: {}, github, failed: false }));

export const expandFor = (
  value: string,
  github: Record<string, unknown>
): string => interpolate(value, { steps: {}, github, failed: false });

const readOutputs = (file: string) =>
  Object.fromEntries(
    readFileSync(file, "utf8")
      .split("\n")
      .filter((line) => line.includes("="))
      .map((line) => [
        line.slice(0, line.indexOf("=")),
        line.slice(line.indexOf("=") + 1),
      ])
  );

type Replay = {
  file: string;
  job: string;
  from: string;
  dir: string;
  env: Record<string, string>;
  context: JobContext;
};

const runOne = (
  step: ReturnType<typeof jobSteps>[number],
  { dir, env, context }: Replay
): StepResult => {
  const output = join(dir, "step-output");
  writeFileSync(output, "");
  const stepEnv = Object.fromEntries(
    Object.entries(step.env ?? {}).map(([name, value]) => [
      name,
      interpolate(String(value).replaceAll("/tmp/", `${dir}/tmp/`), context),
    ])
  );
  const script = interpolate(step.run ?? "", context).replaceAll(
    "/tmp/",
    `${dir}/tmp/`
  );
  const result = spawnSync("bash", ["-e", "-c", script], {
    cwd: join(dir, "checkout"),
    encoding: "utf8",
    env: { ...process.env, ...env, ...stepEnv, GITHUB_OUTPUT: output },
  });
  return {
    outcome: result.status === 0 ? "success" : "failure",
    outputs: readOutputs(output),
  };
};

export const replayJob = (replay: Replay): JobContext => {
  const steps = jobSteps(replay.file, replay.job);
  const first = steps.findIndex(({ name }) => name === replay.from);
  const { context } = replay;
  for (const step of steps.slice(first)) {
    const id = step.id ?? String(step.name);
    const result = runsStep(step.if, context)
      ? runOne(step, replay)
      : { outcome: "skipped", outputs: {} };
    context.steps[id] = result;
    context.failed ||= result.outcome === "failure";
  }
  return context;
};
