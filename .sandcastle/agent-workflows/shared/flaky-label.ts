import { expect, it } from "vitest";
import { spawnSync } from "node:child_process";
import {
  chmodSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { putGithubWriteOnPath, SLOW_DOWN } from "./fake-github-write";

type FlakyLabel = {
  stepScript: string;
  flakyCall: string;
  failuresBeforeItWorks: number;
  env?: Record<string, string>;
  ghPrintsByStartOfArguments?: Record<string, string>;
  filesUnderTmp?: Record<string, string>;
};

const writeExecutable = (path: string, content: string) => {
  writeFileSync(path, content);
  chmodSync(path, 0o755);
};

const fakeGhFailingTransiently = (
  dir: string,
  flakyCall: string,
  ghPrints: Record<string, string>
) => {
  const cases = Object.entries(ghPrints).map(([start, printed], index) => {
    writeFileSync(join(dir, `printed-${index}`), printed);
    return `  "${start}"*) cat "${dir}/printed-${index}" ;;`;
  });
  writeExecutable(
    join(dir, "gh"),
    `#!/bin/bash
echo "gh $*" >> "${dir}/calls"
if [ "$*" = "${flakyCall}" ]; then
  left=$(cat "${dir}/failures")
  if [ "$left" -gt 0 ]; then
    echo $((left - 1)) > "${dir}/failures"
    echo "gh: 504 Gateway Timeout (HTTP 504)" >&2
    exit 1
  fi
fi
case "$*" in
${cases.join("\n")}
esac
exit 0
`
  );
};

const fakeSleepThatOnlyRecords = (dir: string) =>
  writeExecutable(
    join(dir, "sleep"),
    `#!/bin/bash
echo "sleep $*" >> "${dir}/calls"
`
  );

const workspaceWith = (
  filesUnderTmp: Record<string, string>,
  failures: number
) => {
  const dir = mkdtempSync(join(tmpdir(), "flaky-label-"));
  mkdirSync(join(dir, "tmp"));
  for (const [name, content] of Object.entries(filesUnderTmp)) {
    mkdirSync(dirname(join(dir, "tmp", name)), { recursive: true });
    writeFileSync(join(dir, "tmp", name), content);
  }
  for (const empty of ["calls", "output", "env"]) {
    writeFileSync(join(dir, empty), "");
  }
  writeFileSync(join(dir, "failures"), String(failures));
  return dir;
};

export const runWithAFlakyLabel = ({
  stepScript,
  flakyCall,
  failuresBeforeItWorks,
  env = {},
  ghPrintsByStartOfArguments = {},
  filesUnderTmp = {},
}: FlakyLabel) => {
  const dir = workspaceWith(filesUnderTmp, failuresBeforeItWorks);
  fakeGhFailingTransiently(dir, flakyCall, ghPrintsByStartOfArguments);
  putGithubWriteOnPath(dir);
  fakeSleepThatOnlyRecords(dir);
  const script = stepScript.replaceAll("/tmp/", `${dir}/tmp/`);
  const result = spawnSync("bash", ["-e", "-c", script], {
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      GITHUB_OUTPUT: join(dir, "output"),
      GITHUB_ENV: join(dir, "env"),
      GH_REPO: "R",
      RUN_URL: "https://run",
      ...env,
    },
  });
  const calls = readFileSync(join(dir, "calls"), "utf8")
    .split("\n")
    .filter(Boolean);
  return {
    status: result.status,
    tries: calls.filter((each) => each === `gh ${flakyCall}`).length,
    sleeps: calls.filter((each) => each.startsWith("sleep ")),
  };
};

const sleeps = (count: number) =>
  SLOW_DOWN.slice(0, count).map((seconds) => `sleep ${seconds}`);

const TRIES = SLOW_DOWN.length + 1;

const OUTCOMES = {
  answeredAtOnce: { status: 0, tries: 1, sleeps: [] as string[] },
  recoveredOnTheThirdTry: { status: 0, tries: 3, sleeps: sleeps(2) },
  recoveredOnTheLastTry: { status: 0, tries: TRIES, sleeps: sleeps(TRIES - 1) },
  failedEveryTry: { status: 1, tries: TRIES, sleeps: sleeps(TRIES - 1) },
};

type Outcome = typeof OUTCOMES.answeredAtOnce;
type Run = (failures: number) => ReturnType<typeof runWithAFlakyLabel>;

export const itRetriesTheLabel = (
  run: Run,
  sleepsOfTheStepItself: string[] = []
) => {
  const after = (expected: Outcome) => ({
    ...expected,
    sleeps: [...sleepsOfTheStepItself, ...expected.sleeps],
  });

  it("labels once when GitHub answers", () => {
    expect(run(0)).toEqual(after(OUTCOMES.answeredAtOnce));
  });

  it("tries again after a failure GitHub recovers from", () => {
    expect(run(2)).toEqual(after(OUTCOMES.recoveredOnTheThirdTry));
  });

  it("outlasts an outage of more than ten minutes", () => {
    expect(run(TRIES - 1)).toEqual(after(OUTCOMES.recoveredOnTheLastTry));
  });

  it("fails the run once every try failed", () => {
    expect(run(TRIES)).toEqual(after(OUTCOMES.failedEveryTry));
  });
};
