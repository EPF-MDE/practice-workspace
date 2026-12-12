import { execFileSync } from "node:child_process";
import {
  chmodSync,
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, it } from "vitest";
import { describeWhereBashRunsTheStep } from "../shared/bash-version";
import { BODY_FILE, commentOn } from "../shared/fake-github-write";
import { putGithubWriteOnPath } from "../shared/fake-github-write";
import { replayJob } from "../shared/replay-job";

const BRANCH = "feature";
const RUN_ID = "555";
const FALLBACK_BRANCH = `${BRANCH}-${RUN_ID}`;
const DRAFT_URL = "https://github.com/owner/repo/pull/9";

type Run = {
  review: "success" | "failure";
  commits: number;
  state?: "OPEN" | "MERGED" | "CLOSED";
  movedDuringTheRun?: boolean;
  mergedDuringCheck?: boolean;
  agentVerdict?: string;
  status?: { state: string; description: string };
};

const git = (cwd: string, ...args: string[]) =>
  execFileSync(
    "git",
    ["-c", "user.name=test", "-c", "user.email=test@example.com", ...args],
    { cwd, encoding: "utf8" }
  ).trim();

const writeExecutable = (path: string, content: string) => {
  writeFileSync(path, content);
  chmodSync(path, 0o755);
};

const aPullRequestOnARemote = (
  dir: string,
  { commits, movedDuringTheRun }: Run
) => {
  const origin = join(dir, "origin.git");
  const checkout = join(dir, "checkout");
  execFileSync("git", ["init", "-q", "--bare", origin]);
  execFileSync("git", ["init", "-q", "-b", BRANCH, checkout]);
  git(checkout, "commit", "-q", "--allow-empty", "-m", "the pull request");
  git(checkout, "push", "-q", origin, BRANCH);
  const headSha = git(checkout, "rev-parse", "HEAD");
  if (movedDuringTheRun) {
    const moved = git(
      checkout,
      "commit-tree",
      "HEAD^{tree}",
      "-p",
      "HEAD",
      "-m",
      "a person's push"
    );
    git(checkout, "push", "-q", origin, `${moved}:refs/heads/${BRANCH}`);
  }
  for (let commit = 0; commit < commits; commit += 1) {
    git(
      checkout,
      "commit",
      "-q",
      "--allow-empty",
      "-m",
      `the review's fix ${commit}`
    );
  }
  return { origin, headSha, agentHead: git(checkout, "rev-parse", "HEAD") };
};

const fakeGitHub = (dir: string, state: string, mergedDuringCheck = false) => {
  writeFileSync(join(dir, "calls"), "");
  writeFileSync(join(dir, "comments"), "");
  writeExecutable(
    join(dir, "gh"),
    `#!/bin/bash
echo "$*" >> "${dir}/calls"
case "$*" in
  "pr view 7 --json state --jq .state")
    if [ -f "${dir}/merged" ]; then echo MERGED; else echo ${state}; fi ;;
  "pr view 7 --json title --jq .title") echo "A change" ;;
  "pr create "*) echo "${DRAFT_URL}" ;;
  "${commentOn("owner/repo", 7)}"*) cat ${BODY_FILE} >> "${dir}/comments" ;;
  "api --method POST repos/owner/repo/issues/7/labels "*) ;;
  "api --method DELETE repos/owner/repo/issues/7/labels/"*) ;;
  "api --method POST repos/owner/repo/statuses/"*) ;;
  "pr ready 7") ;;
  *) echo "unexpected gh $*" >&2; exit 1 ;;
esac
`
  );
  writeExecutable(
    join(dir, "npm"),
    mergedDuringCheck
      ? `#!/bin/bash\ntouch "${dir}/merged"\n`
      : "#!/bin/bash\nexit 0\n"
  );
  putGithubWriteOnPath(dir);
};

const theRunsFiles = (dir: string, run: Run) => {
  mkdirSync(join(dir, "tmp"));
  if (run.agentVerdict) {
    writeFileSync(join(dir, "tmp", "review-verdict.md"), run.agentVerdict);
  }
  if (run.review === "failure") {
    return;
  }
  writeFileSync(join(dir, "review-replies.json"), "[]");
  writeFileSync(join(dir, "review-comments.json"), '{"comments":[]}');
  writeFileSync(join(dir, "review-status.json"), JSON.stringify(run.status));
};

const theJobsEnv = (dir: string, origin: string, headSha: string) => ({
  PATH: `${dir}:${process.env.PATH}`,
  RUNNER_TEMP: dir,
  GH_REPO: "owner/repo",
  PR_NUMBER: "7",
  BRANCH,
  FALLBACK_BRANCH,
  BASE_REF: "main",
  HEAD_SHA: headSha,
  RUN_URL: "https://run",
  GIT_CONFIG_COUNT: "1",
  GIT_CONFIG_KEY_0: `url.${origin}.insteadOf`,
  GIT_CONFIG_VALUE_0: "https://github.com/owner/repo.git",
});

const afterTheAgent = (review: Run["review"]) => ({
  failed: review === "failure",
  github: {
    event: { pull_request: { number: 7 } },
    run_id: RUN_ID,
    run_attempt: 1,
  },
  steps: {
    slot: { outcome: "success", outputs: {} },
    scope: { outcome: "success", outputs: { docs_only: "false" } },
    review: { outcome: review, outputs: {} },
  },
});

const replay = (run: Run) => {
  const dir = mkdtempSync(join(tmpdir(), "review-broken-"));
  const { origin, headSha, agentHead } = aPullRequestOnARemote(dir, run);
  fakeGitHub(dir, run.state ?? "OPEN", run.mergedDuringCheck);
  theRunsFiles(dir, run);
  replayJob({
    file: "agent-review.yml",
    job: "review",
    from: "Push the review's fixes",
    dir,
    env: theJobsEnv(dir, origin, headSha),
    context: afterTheAgent(run.review),
  });
  const onOrigin = (branch: string) =>
    existsSync(join(origin, "refs", "heads", branch))
      ? git(origin, "rev-parse", branch)
      : undefined;
  const calls = readFileSync(join(dir, "calls"), "utf8").split("\n");
  return {
    headSha,
    agentHead,
    branch: onOrigin(BRANCH),
    fallback: onOrigin(FALLBACK_BRANCH),
    comment: readFileSync(join(dir, "comments"), "utf8"),
    drafts: calls.filter((call) => call.startsWith("pr create ")),
    status: calls.find((call) => call.includes("/statuses/")),
    labelled: calls.some((call) => call.includes("labels[]=agent:blocked")),
    markedReady: calls.includes("pr ready 7"),
    autoMerge: calls.some((call) => call.startsWith("pr merge")),
  };
};

const PASS = "## Standards: PASS\n\n## Spec: PASS\n";

const failing = {
  state: "failure",
  description: "The review left 1 finding.",
};

describeWhereBashRunsTheStep(
  "a review run that broke after its agent committed",
  () => {
    it("saves the commits on their own branch, with a draft, and leaves the branch under review", () => {
      const run = replay({ review: "failure", commits: 2, agentVerdict: PASS });

      expect(run.fallback).toBe(run.agentHead);
      expect(run.branch).toBe(run.headSha);
      expect(run.drafts).toHaveLength(1);
      expect(run.drafts[0]).toContain(
        `--draft --base main --head ${FALLBACK_BRANCH}`
      );
      expect(run.comment).toContain(DRAFT_URL);
      expect(run.comment).toContain("agent:review");
      expect(run.comment.startsWith("## Standards:")).toBe(false);
    });

    it.each(["MERGED", "CLOSED"] as const)(
      "saves the commits and names their branch on a pull request %s during the run",
      (state) => {
        const run = replay({
          review: "failure",
          commits: 1,
          state,
          agentVerdict: PASS,
        });

        expect(run.fallback).toBe(run.agentHead);
        expect(run.drafts).toEqual([]);
        expect(run.comment).toContain(FALLBACK_BRANCH);
        expect(run.labelled).toBe(false);
      }
    );

    it("pushes nothing, and claims no saved fixes, when the agent made no commit", () => {
      const run = replay({ review: "failure", commits: 0 });

      expect([run.branch, run.fallback]).toEqual([run.headSha, undefined]);
      expect(run.drafts).toEqual([]);
      expect(run.comment).not.toContain(FALLBACK_BRANCH);
      expect(run.comment).toContain("agent:review");
    });

    it.each<[string, Pick<Run, "commits" | "state">]>([
      ["the pull request open", { commits: 1 }],
      ["the pull request merged", { commits: 1, state: "MERGED" }],
      ["no commit", { commits: 0 }],
    ])("stays red, and enables no auto-merge, with %s", (_case, how) => {
      const run = replay({ review: "failure", agentVerdict: PASS, ...how });

      expect(run.status).toContain(
        `statuses/${run.headSha} -f state=failure -f context=agent-review -f description=The review run broke before its verdict.`
      );
      expect(run.autoMerge).toBe(false);
      expect(run.labelled).toBe(how.state === undefined);
    });
  }
);

describeWhereBashRunsTheStep("a review run whose agent finished", () => {
  it("pushes its fixes to the branch under review", () => {
    const run = replay({
      review: "success",
      commits: 1,
      agentVerdict: PASS,
      status: failing,
    });

    expect([run.branch, run.fallback]).toEqual([run.agentHead, undefined]);
    expect(run.drafts).toEqual([]);
    expect(run.status).toContain(`statuses/${run.agentHead} -f state=failure`);
    expect(run.comment.startsWith(PASS)).toBe(true);
  });

  it("saves its fixes on their own branch, with a draft, when the branch moved", () => {
    const run = replay({
      review: "success",
      commits: 1,
      movedDuringTheRun: true,
      agentVerdict: PASS,
      status: failing,
    });

    expect(run.fallback).toBe(run.agentHead);
    expect(run.branch).not.toBe(run.agentHead);
    expect(run.drafts).toHaveLength(1);
    expect(run.comment).toContain(DRAFT_URL);
    expect(run.labelled).toBe(true);
    expect(run.status).toContain(`statuses/${run.headSha} -f state=failure`);
  });
});

describeWhereBashRunsTheStep(
  "a pull request merged during a review that finished",
  () => {
    it("opens the draft for a push rejected on a pull request merged during the run, as before", () => {
      const run = replay({
        review: "success",
        commits: 1,
        movedDuringTheRun: true,
        state: "MERGED",
        agentVerdict: PASS,
        status: failing,
      });

      expect(run.fallback).toBe(run.agentHead);
      expect(run.drafts).toHaveLength(1);
    });

    it("neither marks ready nor blocks a pull request merged while check ran", () => {
      const run = replay({
        review: "success",
        commits: 1,
        mergedDuringCheck: true,
        agentVerdict: PASS,
        status: { state: "success", description: "Both axes pass." },
      });

      expect(run.branch).toBe(run.agentHead);
      expect(run.markedReady).toBe(false);
      expect(run.labelled).toBe(false);
      expect(run.autoMerge).toBe(false);
    });
  }
);
