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

export type FlakyLabel = {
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
    echo "GraphQL: Something went wrong while executing your query." >&2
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

export const RETRIED = {
  answeredAtOnce: { status: 0, tries: 1, sleeps: [] as string[] },
  recoveredOnTheThirdTry: {
    status: 0,
    tries: 3,
    sleeps: ["sleep 5", "sleep 15"],
  },
  failedThreeTimes: { status: 1, tries: 3, sleeps: ["sleep 5", "sleep 15"] },
};
