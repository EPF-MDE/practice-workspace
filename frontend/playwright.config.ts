import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { defineConfig, devices } from "@playwright/test";
import { freePorts } from "../scripts/free-ports.ts";
import { staleBuild } from "../scripts/stale-build.ts";
import { demoCourse, localInstance } from "./instance.ts";
import { DRAWING_WITH_THE_MOUSE } from "./tests/helpers/draw";
import { writeCourseWithAGroupPerRun } from "./tests/helpers/group-per-run";
import { writeRosterWithAStudentPerRun } from "./tests/helpers/student-per-run";

const isWorker = process.env.TEST_WORKER_INDEX !== undefined;

const stale = isWorker ? undefined : staleBuild(import.meta.dirname);
if (stale) {
  console.error(stale);
  process.exit(1);
}

const PORT_VARIABLES = [
  "PRACTICE_WORKSPACE_TEST_PORT",
  "PRACTICE_WORKSPACE_READS_NOTHING_TEST_PORT",
  "PRACTICE_WORKSPACE_EVAL_PATH_TEST_PORT",
  "PRACTICE_WORKSPACE_CALL_LIST_TEST_PORT",
] as const;
type PortVariable = (typeof PORT_VARIABLES)[number];

if (!isWorker) {
  const ports = freePorts(PORT_VARIABLES.length);
  PORT_VARIABLES.forEach((variable, index) => {
    process.env[variable] = ports[index];
  });
}

const portFor = (variable: PortVariable) => {
  const port = process.env[variable];
  if (!port) throw new Error(`${variable} has no port`);
  return port;
};

const readingNothing = resolve(
  import.meta.dirname,
  "../backend/tests/fixtures/courses/reads-nothing"
);
const READS_NOTHING = /reads-nothing\.spec\.ts/;
const EVAL_PATH = /eval-(path|ending)\.spec\.ts/;
const CALL_LIST = /eval-call-list\.spec\.ts/;
const ON_THEIR_OWN_INSTANCE = [READS_NOTHING, EVAL_PATH, CALL_LIST];
const DRAWS_WITH_THE_MOUSE = new RegExp(DRAWING_WITH_THE_MOUSE);
const DRAWING_TEST_TIMEOUT = 120_000;

type InstanceEnv = ReturnType<typeof localInstance>["env"];

const temporaryFolder = (prefix: string) => {
  const into = mkdtempSync(join(tmpdir(), `practice-workspace-${prefix}-`));
  process.on("exit", () => rmSync(into, { recursive: true, force: true }));
  return into;
};

const aStudentPerRun = (env: InstanceEnv): InstanceEnv => {
  if (isWorker) return env;
  const into = temporaryFolder("roster");
  const { roster, readings } = writeRosterWithAStudentPerRun(
    env.WORKSPACE_ROSTER_FILE,
    env.WORKSPACE_REPOSITORY_READINGS_DIR,
    into
  );
  return {
    ...env,
    WORKSPACE_ROSTER_FILE: roster,
    WORKSPACE_REPOSITORY_READINGS_DIR: readings,
  };
};

const aGroupPerRun = (env: InstanceEnv): InstanceEnv => {
  if (isWorker) return env;
  const into = temporaryFolder("groups");
  const { course, roster, readings } = writeCourseWithAGroupPerRun(
    {
      courseFolder: env.WORKSPACE_COURSE_FOLDER,
      roster: env.WORKSPACE_ROSTER_FILE,
      fixtures: env.WORKSPACE_REPOSITORY_READINGS_DIR,
    },
    into
  );
  return {
    ...env,
    WORKSPACE_COURSE_FOLDER: course,
    WORKSPACE_ROSTER_FILE: roster,
    WORKSPACE_REPOSITORY_READINGS_DIR: readings,
  };
};

const instance = (
  courseFolder: string,
  portVariable: PortVariable,
  adapt: (env: InstanceEnv) => Record<string, string> = (env) => env
) => {
  const local = localInstance(
    courseFolder,
    portFor(portVariable),
    "playwright"
  );
  const { baseURL, cwd, command } = local;
  const env = adapt(local.env);
  return {
    baseURL,
    webServer: {
      cwd,
      command: command.join(" "),
      env,
      url: `${baseURL}/api/health`,
      reuseExistingServer: false,
    },
  };
};

const demo = instance(demoCourse, "PRACTICE_WORKSPACE_TEST_PORT", (env) =>
  aGroupPerRun(aStudentPerRun(env))
);
const nothing = instance(
  readingNothing,
  "PRACTICE_WORKSPACE_READS_NOTHING_TEST_PORT",
  aStudentPerRun
);
const A_DAY_IN_MINUTES = "1440";
const evalPath = instance(
  demoCourse,
  "PRACTICE_WORKSPACE_EVAL_PATH_TEST_PORT",
  (env) => ({
    ...aGroupPerRun(env),
    WORKSPACE_DEBRIEF_MINUTES_BEFORE_THE_END: A_DAY_IN_MINUTES,
  })
);
const callList = instance(
  demoCourse,
  "PRACTICE_WORKSPACE_CALL_LIST_TEST_PORT",
  aGroupPerRun
);

export default defineConfig({
  testDir: "./tests",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: { trace: "on-first-retry" },
  projects: [
    {
      name: "chromium",
      testIgnore: ON_THEIR_OWN_INSTANCE,
      grepInvert: DRAWS_WITH_THE_MOUSE,
      use: { ...devices["Desktop Chrome"], baseURL: demo.baseURL },
    },
    {
      name: "chromium, drawing with the mouse",
      testIgnore: ON_THEIR_OWN_INSTANCE,
      grep: DRAWS_WITH_THE_MOUSE,
      timeout: DRAWING_TEST_TIMEOUT,
      use: { ...devices["Desktop Chrome"], baseURL: demo.baseURL },
    },
    {
      name: "chromium, a Course reading nothing when none is declared",
      testMatch: READS_NOTHING,
      use: { ...devices["Desktop Chrome"], baseURL: nothing.baseURL },
    },
    {
      name: "chromium, the Eval's Path on the Demo course's question sets",
      testMatch: EVAL_PATH,
      use: { ...devices["Desktop Chrome"], baseURL: evalPath.baseURL },
    },
    {
      name: "chromium, the Call list, on an Instance whose Proposals wait for no other test's",
      testMatch: CALL_LIST,
      use: { ...devices["Desktop Chrome"], baseURL: callList.baseURL },
    },
  ],
  webServer: [
    demo.webServer,
    nothing.webServer,
    evalPath.webServer,
    callList.webServer,
  ],
});
