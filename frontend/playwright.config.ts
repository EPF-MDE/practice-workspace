import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { defineConfig, devices } from "@playwright/test";
import { staleBuild } from "../scripts/stale-build.ts";
import { demoCourse, localInstance } from "./instance.ts";
import { DRAWING_WITH_THE_MOUSE } from "./tests/helpers/draw";
import { writeRosterWithAStudentPerRun } from "./tests/helpers/student-per-run";

const isWorker = process.env.TEST_WORKER_INDEX !== undefined;

const stale = isWorker ? undefined : staleBuild(import.meta.dirname);
if (stale) {
  console.error(stale);
  process.exit(1);
}

const freePort = () =>
  execFileSync(process.execPath, [
    "-e",
    'const s=require("node:net").createServer();s.listen(0,"127.0.0.1",()=>{process.stdout.write(String(s.address().port));s.close()})',
  ]).toString();

const portFor = (variable: string) => {
  if (!isWorker || !process.env[variable]) {
    process.env[variable] = freePort();
  }
  return process.env[variable];
};

const readingNothing = resolve(
  import.meta.dirname,
  "../backend/tests/fixtures/courses/reads-nothing"
);
const READS_NOTHING = /reads-nothing\.spec\.ts/;
const EVAL_PATH = /eval-path\.spec\.ts/;
const DRAWS_WITH_THE_MOUSE = new RegExp(DRAWING_WITH_THE_MOUSE);
const DRAWING_TEST_TIMEOUT = 120_000;

type InstanceEnv = ReturnType<typeof localInstance>["env"];

const aStudentPerRun = (env: InstanceEnv): Partial<InstanceEnv> => {
  if (isWorker) return {};
  const into = mkdtempSync(join(tmpdir(), "practice-workspace-roster-"));
  process.on("exit", () => rmSync(into, { recursive: true, force: true }));
  const { roster, readings } = writeRosterWithAStudentPerRun(
    env.WORKSPACE_ROSTER_FILE,
    env.WORKSPACE_REPOSITORY_READINGS_DIR,
    into
  );
  return {
    WORKSPACE_ROSTER_FILE: roster,
    WORKSPACE_REPOSITORY_READINGS_DIR: readings,
  };
};

const instance = (
  courseFolder: string,
  portVariable: string,
  adapt: (env: InstanceEnv) => Partial<Record<string, string>> = () => ({})
) => {
  const local = localInstance(
    courseFolder,
    portFor(portVariable),
    "playwright"
  );
  const { baseURL, cwd, command } = local;
  const env = { ...local.env, ...adapt(local.env) };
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

const demo = instance(
  demoCourse,
  "PRACTICE_WORKSPACE_TEST_PORT",
  aStudentPerRun
);
const nothing = instance(
  readingNothing,
  "PRACTICE_WORKSPACE_READS_NOTHING_TEST_PORT"
);
const A_DAY_IN_MINUTES = "1440";
const evalPath = instance(
  demoCourse,
  "PRACTICE_WORKSPACE_EVAL_PATH_TEST_PORT",
  () => ({ WORKSPACE_DEBRIEF_MINUTES_BEFORE_THE_END: A_DAY_IN_MINUTES })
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
      testIgnore: [READS_NOTHING, EVAL_PATH],
      grepInvert: DRAWS_WITH_THE_MOUSE,
      use: { ...devices["Desktop Chrome"], baseURL: demo.baseURL },
    },
    {
      name: "chromium, drawing with the mouse",
      testIgnore: [READS_NOTHING, EVAL_PATH],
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
  ],
  webServer: [demo.webServer, nothing.webServer, evalPath.webServer],
});
