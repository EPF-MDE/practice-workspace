import { spawnSync } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import {
  type Choice,
  chooseReview,
  type Git,
  readChoice,
  whichReviewRan,
} from "./delta";

const repo = () => {
  const dir = mkdtempSync(join(tmpdir(), "review-delta-"));
  const git: Git = (...args) => {
    const { status, stdout } = spawnSync("git", args, {
      cwd: dir,
      encoding: "utf8",
    });
    return { status: status ?? 128, stdout };
  };
  const run = (...args: string[]) => {
    const { status, stdout } = git(...args);
    if (status !== 0) throw new Error(`git ${args.join(" ")} failed`);
    return stdout.trim();
  };
  const write = (file: string, lines: string[]) =>
    writeFileSync(join(dir, file), `${lines.join("\n")}\n`);
  const commit = (message: string) => {
    run("add", "-A");
    run("commit", "--quiet", "-m", message);
    return run("rev-parse", "HEAD");
  };
  run("init", "--quiet", "--initial-branch=main");
  run("config", "user.email", "test@example.com");
  run("config", "user.name", "test");
  write("f.txt", ["one", "two", "three"]);
  commit("base");
  run("checkout", "--quiet", "-b", "pr");
  write("f.txt", ["one", "TWO", "three"]);
  commit("the pull request's change");
  write("g.txt", ["new file"]);
  const reviewed = commit("its second commit");
  return { git, run, write, commit, reviewed };
};

const many = (count: number, word: string) =>
  Array.from({ length: count }, (_, i) => `${word} ${i}`);

type Head = { oid: string; state?: string };
const head = ({ oid, state }: Head) => ({
  oid,
  status: state === undefined ? null : { context: { state } },
});
const timeline = (...nodes: object[]) => ({
  data: { repository: { pullRequest: { timelineItems: { nodes } } } },
});
const pushed = (h: Head) => ({ commit: head(h) });
const forcePushed = (before: Head, after: Head) => ({
  beforeCommit: head(before),
  afterCommit: head(after),
});

type Arranged = { history: unknown; newHead: string; checkPasses?: boolean };

const choose = (
  git: Git,
  { history, newHead, checkPasses = true }: Arranged
) => {
  let checked = false;
  const choice = chooseReview({
    timeline: history,
    head: newHead,
    base: "main",
    git,
    check: () => {
      checked = true;
      return checkPasses;
    },
  });
  return { choice, checked };
};

const addFix = (r: ReturnType<typeof repo>, lines = ["new file", "fixed"]) => {
  r.write("g.txt", lines);
  return r.commit("a fix");
};

const rebaseWithConflict = (r: ReturnType<typeof repo>) => {
  r.run("checkout", "--quiet", "main");
  r.write("f.txt", ["ONE", "two", "three"]);
  r.write("h.txt", many(300, "from main"));
  r.commit("main moves on");
  r.run("checkout", "--quiet", "pr");
  r.git("rebase", "--quiet", "main");
  r.write("f.txt", ["ONE", "TWO", "three"]);
  r.run("add", "f.txt");
  r.run("-c", "core.editor=true", "rebase", "--continue");
  return r.run("rev-parse", "HEAD");
};

describe("a delta review", () => {
  it("reads the range-diff after a rebase that resolved a small conflict, not what the base brought", () => {
    const r = repo();
    const rebased = rebaseWithConflict(r);

    const { choice, checked } = choose(r.git, {
      history: timeline(
        forcePushed(
          { oid: r.reviewed, state: "SUCCESS" },
          { oid: rebased, state: "PENDING" }
        )
      ),
      newHead: rebased,
    });

    expect(checked).toBe(true);
    expect(choice).toMatchObject({
      kind: "delta",
      reviewed: r.reviewed,
      rebased: true,
    });
    expect(choice.kind === "delta" && choice.command).toMatch(
      new RegExp(
        `^git range-diff \\w+\\.\\.${r.reviewed} \\w+\\.\\.${rebased}$`
      )
    );
    expect(choice.kind === "delta" && choice.lines).toBeLessThan(10);
  });

  it("reads the plain diff after a fix commit on top of the passed head", () => {
    const r = repo();
    const fixed = addFix(r);

    const { choice } = choose(r.git, {
      history: timeline(
        pushed({ oid: r.reviewed, state: "SUCCESS" }),
        pushed({ oid: fixed })
      ),
      newHead: fixed,
    });

    expect(choice).toEqual({
      kind: "delta",
      reviewed: r.reviewed,
      rebased: false,
      command: `git diff ${r.reviewed}..${fixed}`,
      lines: 1,
    });
  });
});

describe("the last reviewed head", () => {
  it("passes over a newer head whose status is still pending", () => {
    const r = repo();
    const fixed = addFix(r);

    const { choice } = choose(r.git, {
      history: timeline(
        forcePushed(
          { oid: "0".repeat(40) },
          { oid: r.reviewed, state: "SUCCESS" }
        ),
        pushed({ oid: "1".repeat(40), state: "PENDING" }),
        pushed({ oid: fixed, state: "PENDING" })
      ),
      newHead: fixed,
    });

    expect(choice).toMatchObject({ kind: "delta", reviewed: r.reviewed });
  });
});

describe("a delta over the cap", () => {
  it("counts a commit the range-diff could not pair as its whole patch", () => {
    const r = repo();
    rebaseWithConflict(r);
    r.write("i.txt", many(200, "added after the rebase"));
    const grown = r.commit("a large commit");

    const { choice, checked } = choose(r.git, {
      history: timeline(
        forcePushed({ oid: r.reviewed, state: "SUCCESS" }, { oid: grown })
      ),
      newHead: grown,
    });

    expect(choice.kind).toBe("full");
    expect(checked).toBe(false);
  });

  it("counts such a commit in a pull request of ten commits or more", () => {
    const r = repo();
    for (let i = 0; i < 9; i++) {
      r.write(`small${i}.txt`, [`small ${i}`]);
      r.commit(`small commit ${i}`);
    }
    const reviewed = r.run("rev-parse", "HEAD");
    rebaseWithConflict(r);
    r.write("i.txt", many(200, "added after the rebase"));
    const grown = r.commit("a large commit");

    const { choice } = choose(r.git, {
      history: timeline(
        forcePushed({ oid: reviewed, state: "SUCCESS" }, { oid: grown })
      ),
      newHead: grown,
    });

    expect(choice.kind).toBe("full");
  });
});

const fullReviewCases: [string, (r: ReturnType<typeof repo>) => Arranged][] = [
  [
    "the last review failed",
    (r) => ({
      history: timeline(pushed({ oid: r.reviewed, state: "FAILURE" })),
      newHead: addFix(r),
    }),
  ],
  [
    "the most recent final status is a failure, even with an older pass",
    (r) => {
      const failed = addFix(r);
      const fixed = addFix(r, ["new file", "fixed again"]);
      return {
        history: timeline(
          pushed({ oid: r.reviewed, state: "SUCCESS" }),
          pushed({ oid: failed, state: "ERROR" })
        ),
        newHead: fixed,
      };
    },
  ],
  [
    "no earlier head has a status",
    (r) => ({
      history: timeline(pushed({ oid: r.reviewed })),
      newHead: addFix(r),
    }),
  ],
  [
    "only the new head has one",
    (r) => {
      const fixed = addFix(r);
      return {
        history: timeline(pushed({ oid: fixed, state: "SUCCESS" })),
        newHead: fixed,
      };
    },
  ],
  [
    "the delta is over the cap",
    (r) => ({
      history: timeline(pushed({ oid: r.reviewed, state: "SUCCESS" })),
      newHead: addFix(r, many(151, "line")),
    }),
  ],
  [
    "a merge of the base came after the passed head",
    (r) => {
      r.run("checkout", "--quiet", "main");
      r.write("h.txt", ["from main"]);
      r.commit("main moves on");
      r.run("checkout", "--quiet", "pr");
      r.run("merge", "--quiet", "--no-edit", "main");
      return {
        history: timeline(pushed({ oid: r.reviewed, state: "SUCCESS" })),
        newHead: r.run("rev-parse", "HEAD"),
      };
    },
  ],
  [
    "the passed head cannot be fetched",
    (r) => ({
      history: timeline(pushed({ oid: "f".repeat(40), state: "SUCCESS" })),
      newHead: addFix(r),
    }),
  ],
  [
    "the history could not be read",
    (r) => ({ history: undefined, newHead: addFix(r) }),
  ],
  [
    "the history is not what GitHub answers",
    (r) => ({ history: { data: null }, newHead: addFix(r) }),
  ],
  [
    "npm run check fails on the new head",
    (r) => ({
      history: timeline(pushed({ oid: r.reviewed, state: "SUCCESS" })),
      newHead: addFix(r),
      checkPasses: false,
    }),
  ],
];

describe("the full review", () => {
  it.each(fullReviewCases)("runs when %s", (_, arrange) => {
    const r = repo();
    expect(choose(r.git, arrange(r)).choice.kind).toBe("full");
  });

  it("does not run npm run check when no delta review is possible", () => {
    const r = repo();
    const fixed = addFix(r);

    expect(
      choose(r.git, {
        history: timeline(pushed({ oid: r.reviewed, state: "FAILURE" })),
        newHead: fixed,
      }).checked
    ).toBe(false);
  });

  it("runs when no choice was written", () => {
    const missing = join(
      mkdtempSync(join(tmpdir(), "review-choice-")),
      "none.json"
    );

    expect(readChoice(missing).kind).toBe("full");
  });
});

describe("the verdict's first line", () => {
  it("names the reviewed head and what a delta review read", () => {
    const delta: Choice = {
      kind: "delta",
      reviewed: "abc1234def",
      rebased: false,
      command: "git diff abc1234def..9876543",
      lines: 3,
    };

    const line = whichReviewRan(delta, "origin/main");

    expect(line).toContain("abc1234");
    expect(line).toContain(delta.command);
  });

  it("says why the full review ran", () => {
    expect(
      whichReviewRan(
        { kind: "full", why: "the last review failed" },
        "origin/main"
      )
    ).toContain("the last review failed");
  });
});
