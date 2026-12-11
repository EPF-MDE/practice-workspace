import { execFileSync, spawnSync } from "node:child_process";
import {
  chmodSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { describe, expect, it } from "vitest";
import { describeWhereBashRunsTheStep } from "../shared/bash-version";
import {
  BODY_FILE,
  commentOn,
  putGithubWriteOnPath,
} from "../shared/fake-github-write";
import { stepScript } from "../shared/step-script";

const step = (name: string) => stepScript("agent-review.yml", "review", name);

const writeExecutable = (path: string, content: string) => {
  writeFileSync(path, content);
  chmodSync(path, 0o755);
};

const git = (cwd: string, ...args: string[]) =>
  execFileSync(
    "git",
    ["-c", "user.name=test", "-c", "user.email=test@example.com", ...args],
    { cwd, encoding: "utf8" }
  ).trim();

const docsOnly = (changed: string[]): string => {
  const dir = mkdtempSync(join(tmpdir(), "review-scope-"));
  git(dir, "init", "-q");
  git(dir, "commit", "-q", "--allow-empty", "-m", "base");
  git(dir, "update-ref", "refs/remotes/origin/main", "HEAD");
  for (const file of changed) {
    mkdirSync(dirname(join(dir, file)), { recursive: true });
    writeFileSync(join(dir, file), "changed\n");
  }
  git(dir, "add", "-A");
  git(dir, "commit", "-q", "--allow-empty", "-m", "the pull request");
  const output = join(dir, "output");
  writeFileSync(output, "");
  execFileSync(
    "bash",
    ["-c", step("Find whether the diff only changes docs")],
    {
      cwd: dir,
      env: {
        ...process.env,
        GITHUB_OUTPUT: output,
        BASE_REF: "main",
        HEAD_SHA: git(dir, "rev-parse", "HEAD"),
      },
    }
  );
  return readFileSync(output, "utf8").trim();
};

describe("a review run's scope", () => {
  it.each([
    [["docs/releases/v0.1.7.md"]],
    [["docs/screenshots/path.png", "README.md"]],
  ])("is docs only for %j", (changed) => {
    expect(docsOnly(changed)).toBe("docs_only=true");
  });

  it.each([
    [["docs/releases/v0.1.7.md", "backend/app/main.py"]],
    [["demo-course/c1.md"]],
    [["backend/tests/fixtures/courses/one-group/c1.md"]],
    [[".claude/skills/code-review/SKILL.md"]],
    [[".sandcastle/agent-workflows/review/prompt.md"]],
    [["CODING_STANDARDS.md"]],
    [["GLOSSARY.md"]],
    [["CLAUDE.md"]],
    [[]],
  ])("is not docs only for %j", (changed) => {
    expect(docsOnly(changed)).toBe("docs_only=false");
  });
});

const installWithAFlakyCommand = (
  stepName: string,
  command: string,
  failures: number
) => {
  const dir = mkdtempSync(join(tmpdir(), "review-install-"));
  writeFileSync(join(dir, "calls"), "");
  writeFileSync(join(dir, "failures"), String(failures));
  for (const installer of ["npm", "npx", "uv", "agent-browser"]) {
    writeExecutable(
      join(dir, installer),
      `#!/bin/bash
echo "${installer} $*" >> "${dir}/calls"
[ "${installer}" = "${command}" ] || exit 0
left=$(cat "${dir}/failures")
if [ "$left" -gt 0 ]; then
  echo $((left - 1)) > "${dir}/failures"
  exit 100
fi
`
    );
  }
  writeExecutable(
    join(dir, "sleep"),
    `#!/bin/bash
echo "sleep $*" >> "${dir}/calls"
`
  );
  const result = spawnSync("bash", ["-e", "-c", step(stepName)], {
    cwd: dir,
    env: { ...process.env, PATH: `${dir}:${process.env.PATH}` },
  });
  const calls = readFileSync(join(dir, "calls"), "utf8")
    .split("\n")
    .filter(Boolean);
  return {
    status: result.status,
    tries: calls.filter((call) => call.startsWith(`${command} `)).length,
    sleeps: calls.filter((call) => call.startsWith("sleep ")),
  };
};

describe.each([
  ["Install dependencies", "npm"],
  ["Install Playwright's Chromium", "npx"],
  ["Install the back end", "uv"],
  ["Install Claude Code", "npm"],
  ["Install agent-browser", "npm"],
])("the review run's %s step", (stepName, command) => {
  const run = (failures: number) =>
    installWithAFlakyCommand(stepName, command, failures);

  it("tries again, 15 then 30 seconds later, after a failure that passes", () => {
    const { status, sleeps } = run(2);

    expect(status).toBe(0);
    expect(sleeps).toEqual(["sleep 15", "sleep 30"]);
  });

  it("fails the run after three failed tries", () => {
    const { status, tries } = run(3);

    expect(status).not.toBe(0);
    expect(tries).toBe(3);
  });
});

const postTheVerdict = (env: Record<string, string>) => {
  const dir = mkdtempSync(join(tmpdir(), "review-verdict-"));
  mkdirSync(join(dir, "tmp"));
  writeExecutable(
    join(dir, "gh"),
    `#!/bin/bash
case "$*" in
  "api --paginate repos/R/actions/runs/9/attempts/1/jobs "*)
    echo '{"jobs":[{"name":"review","steps":[{"name":"Install dependencies","conclusion":"success"},{"name":"Install Playwright\\u0027s Chromium","conclusion":"failure"}]}]}' \\
      | jq -r "\${@: -1}" ;;
  "${commentOn("R", 7)}"*) cp ${BODY_FILE} "${dir}/posted" ;;
  *) echo "unexpected gh $*" >&2; exit 1 ;;
esac
`
  );
  putGithubWriteOnPath(dir);
  const script = step("Post the verdict on the pull request").replaceAll(
    "/tmp/",
    `${dir}/tmp/`
  );
  const result = spawnSync("bash", ["-c", script], {
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      GH_REPO: "R",
      PR_NUMBER: "7",
      RUN_ID: "9",
      RUN_ATTEMPT: "1",
      ACTIONS_TOKEN: "the-github-token",
      RUN_URL: "https://run",
      FALLBACK: "",
      FALLBACK_URL: "",
      ...env,
    },
  });
  expect(result.stderr).toBe("");
  return readFileSync(join(dir, "posted"), "utf8").split("\n")[0];
};

describeWhereBashRunsTheStep("the verdict when no agent ran", () => {
  it("names the setup step that failed", () => {
    expect(postTheVerdict({ SLOT: "skipped", JOB: "failure" })).toContain(
      "**Install Playwright's Chromium**"
    );
  });

  it("names no setup step when the agent ran and wrote no verdict", () => {
    expect(postTheVerdict({ SLOT: "success", JOB: "failure" })).not.toContain(
      "Install Playwright's Chromium"
    );
  });
});
