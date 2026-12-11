import { execFileSync, spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { stepScript } from "../shared/step-script";

const updateEach = stepScript(
  "agent-update-open-prs.yml",
  "update",
  "Update each one with a script"
);

const IDENTITY = {
  GIT_AUTHOR_NAME: "test",
  GIT_AUTHOR_EMAIL: "test@example.com",
  GIT_COMMITTER_NAME: "test",
  GIT_COMMITTER_EMAIL: "test@example.com",
};

const TEN_LINES = "1\n2\n3\n4\n5\n6\n7\n8\n9\n10\n";

type Story = {
  onTheBranch: [file: string, text: string][];
  onMainSince: [file: string, text: string][];
  conflicting?: boolean;
  reviewed?: boolean;
  movedSince?: boolean;
  deletedSince?: boolean;
};

const aRepository = ({
  onTheBranch,
  onMainSince,
  movedSince = false,
  deletedSince = false,
}: Story) => {
  const dir = mkdtempSync(join(tmpdir(), "update-"));
  const origin = join(dir, "origin.git");
  const checkout = join(dir, "checkout");
  execFileSync("git", ["init", "-q", "--bare", "-b", "main", origin]);
  execFileSync("git", ["clone", "-q", origin, checkout]);
  const git = (...args: string[]) =>
    execFileSync("git", args, {
      cwd: checkout,
      encoding: "utf8",
      env: { ...process.env, ...IDENTITY },
    }).trim();
  const commit = (file: string, text: string) => {
    writeFileSync(join(checkout, file), text);
    git("add", file);
    git("commit", "-qm", `${file}: ${text.length} characters`);
  };
  git("checkout", "-qb", "main");
  commit("story.txt", TEN_LINES);
  git("push", "-q", "origin", "main");
  git("checkout", "-qb", "agent/issue-1-1");
  for (const [file, text] of onTheBranch) commit(file, text);
  const head = git("rev-parse", "HEAD");
  if (movedSince) commit("later.txt", "someone else's push");
  git("push", "-q", "origin", "agent/issue-1-1");
  if (deletedSince) git("push", "-q", "origin", "--delete", "agent/issue-1-1");
  git("checkout", "-q", "main");
  for (const [file, text] of onMainSince) commit(file, text);
  git("push", "-q", "origin", "main");
  return { dir, origin, checkout, git, head, main: git("rev-parse", "HEAD") };
};

const update = (story: Story) => {
  const { dir, origin, checkout, git, head, main } = aRepository(story);
  const conflicting = story.conflicting ?? false;
  const reviewed = story.reviewed ?? false;
  const prs = join(dir, "prs.json");
  const results = join(dir, "results.jsonl");
  const output = join(dir, "output");
  writeFileSync(output, "");
  writeFileSync(
    prs,
    JSON.stringify([
      { number: 1, branch: "agent/issue-1-1", head, conflicting, reviewed },
    ])
  );
  const run = spawnSync("bash", ["-c", updateEach], {
    cwd: checkout,
    encoding: "utf8",
    env: {
      ...process.env,
      ...IDENTITY,
      GITHUB_OUTPUT: output,
      PRS: prs,
      RESULTS: results,
      REMOTE: origin,
    },
  });
  if (!story.deletedSince) expect(run.stderr).toBe("");
  expect(run.status).toBe(0);
  const [result] = readFileSync(results, "utf8")
    .split("\n")
    .filter(Boolean)
    .map((line) => JSON.parse(line));
  const pushed = git("ls-remote", origin, "refs/heads/agent/issue-1-1");
  return {
    result,
    main,
    pushed: pushed.split("\t")[0],
    output: readFileSync(output, "utf8"),
    midRebase: existsSync(join(checkout, ".git", "rebase-merge")),
    isAncestor: (ancestor: string, of: string) =>
      spawnSync("git", ["merge-base", "--is-ancestor", ancestor, of], {
        cwd: checkout,
      }).status === 0,
  };
};

describe("updating a factory pull request with a script", {
  timeout: 20_000,
}, () => {
  it("puts it on top of main and keeps the review when its diff is unchanged", () => {
    const { result, main, pushed, output, isAncestor } = update({
      onTheBranch: [["feature.txt", "the feature"]],
      onMainSince: [["other.txt", "the factory fix"]],
    });

    expect(output).toBe(`base=${main}\n`);
    expect(result).toMatchObject({ outcome: "updated", diff: "unchanged" });
    expect(pushed).toBe(result.new);
    expect(isAncestor(main, pushed)).toBe(true);
  });

  it("says the diff changed when main changed lines beside it", () => {
    const { result } = update({
      onTheBranch: [["story.txt", TEN_LINES.replace("5\n", "five\n")]],
      onMainSince: [["story.txt", TEN_LINES.replace("3\n", "three\n")]],
    });

    expect(result).toMatchObject({ outcome: "updated", diff: "changed" });
  });

  it("skips one whose rebase stops, and leaves no rebase behind", () => {
    const { result, pushed, midRebase } = update({
      onTheBranch: [["story.txt", TEN_LINES.replace("5\n", "five\n")]],
      onMainSince: [["story.txt", TEN_LINES.replace("5\n", "FIVE\n")]],
    });

    expect(result).toMatchObject({ outcome: "stopped" });
    expect(pushed).toBe(result.old);
    expect(midRebase).toBe(false);
  });

  it("skips one GitHub calls conflicting without touching it", () => {
    const { result, pushed } = update({
      onTheBranch: [["feature.txt", "the feature"]],
      onMainSince: [["other.txt", "the factory fix"]],
      conflicting: true,
    });

    expect(result).toMatchObject({ outcome: "conflicts" });
    expect(pushed).toBe(result.old);
  });
});

describe("a factory pull request whose review passed", {
  timeout: 20_000,
}, () => {
  it("is neither rebased nor pushed to", () => {
    const { result, pushed } = update({
      onTheBranch: [["feature.txt", "the feature"]],
      onMainSince: [["other.txt", "the factory fix"]],
      reviewed: true,
    });

    expect(result).toMatchObject({ outcome: "reviewed" });
    expect(pushed).toBe(result.old);
  });
});

describe("a branch the update must not push over", { timeout: 20_000 }, () => {
  it("pushes nothing over a branch that moved since the survey", () => {
    const { result, pushed } = update({
      onTheBranch: [["feature.txt", "the feature"]],
      onMainSince: [["other.txt", "the factory fix"]],
      movedSince: true,
    });

    expect(result).toMatchObject({ outcome: "moved" });
    expect(pushed).not.toBe(result.old);
  });

  it("pushes nothing when its branch cannot be fetched", () => {
    const { result, pushed } = update({
      onTheBranch: [["feature.txt", "the feature"]],
      onMainSince: [["other.txt", "the factory fix"]],
      deletedSince: true,
    });

    expect(result).toMatchObject({ outcome: "moved" });
    expect(pushed).toBe("");
  });
});

describe("a factory pull request already on main", { timeout: 20_000 }, () => {
  it("leaves one already on top of main", () => {
    const { result } = update({
      onTheBranch: [["feature.txt", "the feature"]],
      onMainSince: [],
    });

    expect(result).toMatchObject({ outcome: "up-to-date" });
  });

  it("pushes nothing for one whose diff main already has", () => {
    const { result, pushed } = update({
      onTheBranch: [["feature.txt", "the feature"]],
      onMainSince: [
        ["other.txt", "the factory fix"],
        ["feature.txt", "the feature"],
      ],
    });

    expect(result).toMatchObject({ outcome: "superseded" });
    expect(pushed).toBe(result.old);
  });
});
