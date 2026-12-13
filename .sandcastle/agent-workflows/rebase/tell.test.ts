import { spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { addLabel, putGithubWriteOnPath } from "../shared/fake-github-write";
import {
  ACTIONS_TOKEN,
  aBot,
  asArtifacts,
  type Author,
  aPerson,
  mentionsIn,
  stopsOf,
  tellThePerson,
} from "../shared/fake-gh-tell";
import { stepScript } from "../shared/step-script";
import { writeExecutable } from "../shared/test-shell";

const RUN_URL = "https://example.com/run";
const ISSUE = "https://github.com/owner/repo/issues/40";

const aRebaseRun = (pr: string) => {
  const dir = mkdtempSync(join(tmpdir(), "rebase-tell-"));
  mkdirSync(join(dir, "tmp"));
  writeFileSync(join(dir, "tmp", "rebase-blocked.md"), "Both sides rename it.");
  writeExecutable(
    join(dir, "gh"),
    `#!/bin/bash
case "$*" in
  "issue list "*) echo "[]" ;;
  "issue create "*) echo "${ISSUE}" ;;
  "pr view ${pr} --json labels") echo '{"labels":[]}' ;;
  "${addLabel("owner/repo", pr, "agent:blocked")}") ;;
  "api --method POST repos/owner/repo/issues/${pr}/comments -F body=@"*) ;;
  *) echo "unexpected gh $*" >&2; exit 1 ;;
esac
`
  );
  putGithubWriteOnPath(dir);
  const run = (step: string, env: Record<string, string> = {}) => {
    const script = stepScript("agent-rebase.yml", "rebase", step).replaceAll(
      "/tmp/",
      `${dir}/tmp/`
    );
    const { status, stderr } = spawnSync("bash", ["-c", script], {
      encoding: "utf8",
      env: {
        ...process.env,
        PATH: `${dir}:${process.env.PATH}`,
        GH_REPO: "owner/repo",
        GH_TOKEN: "factory-pat",
        PR_NUMBER: pr,
        RUN_URL,
        BASE_REF: "main",
        OUTCOME: "conflicts",
        MARKER: `<!-- factory:rebase #${pr} -->`,
        ...env,
      },
    });
    expect(stderr).not.toContain("unexpected gh");
    return status;
  };
  return {
    handItToAHuman: () => expect(run("Hand it to a human")).toBe(0),
    markBlockedOnFailure: () => expect(run("Mark blocked on failure")).toBe(0),
    stops: () => stopsOf(dir),
  };
};

const tell = (
  stopsByPullRequest: Record<string, Record<string, string>>,
  author: Author = aPerson
) =>
  tellThePerson({
    workflow: "agent-rebase.yml",
    filesUnderTmp: asArtifacts(stopsByPullRequest),
    author,
  });

describe("the rebase tells the person a blocked pull request waits for", () => {
  it("says what stopped, links the logs and the issue, and says what to do next", () => {
    const run = aRebaseRun("7");
    run.handItToAHuman();

    const { status, told } = tell({ "7": run.stops() });

    expect(status).toBe(0);
    expect(told).toHaveLength(1);
    expect(told[0]?.token).toBe(ACTIONS_TOKEN);
    expect(told[0]?.body).toContain("could not be rebased onto `main`");
    expect(told[0]?.body).toContain(ISSUE);
    expect(told[0]?.body).toContain(`(${RUN_URL})`);
    expect(told[0]?.body).toContain("gh workflow run agent-rebase.yml -f pr=7");
    expect(mentionsIn(told[0]?.body ?? "")).toEqual([aPerson.login]);
  });

  it("names both stops of a run that failed after handing it to a human, in one comment", () => {
    const run = aRebaseRun("7");
    run.handItToAHuman();
    run.markBlockedOnFailure();

    const { told } = tell({ "7": run.stops() });

    expect(told).toHaveLength(1);
    expect(told[0]?.body).toContain("could not be rebased");
    expect(told[0]?.body).toContain("the rebase run failed");
  });

  it("tells each blocked pull request of the matrix on its own, and nobody on the others", () => {
    const blocked = aRebaseRun("7");
    blocked.markBlockedOnFailure();
    const rebased = aRebaseRun("8");

    const { told } = tell({ "7": blocked.stops(), "8": rebased.stops() });

    expect(told.map(({ pr }) => pr)).toEqual(["7"]);
  });

  it("mentions nobody when the author is a bot", () => {
    const run = aRebaseRun("7");
    run.markBlockedOnFailure();

    const { told } = tell({ "7": run.stops() }, aBot);

    expect(mentionsIn(told[0]?.body ?? "")).toEqual([]);
  });
});
