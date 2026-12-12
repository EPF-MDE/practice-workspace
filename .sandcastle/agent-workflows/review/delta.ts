import { readFileSync } from "node:fs";
import { z } from "zod/v4";

const DELTA_CAP = 150;
export const CHOICE_FILE = "/tmp/review-choice.json";

const choiceSchema = z.discriminatedUnion("kind", [
  z.object({ kind: z.literal("full"), why: z.string() }),
  z.object({
    kind: z.literal("delta"),
    reviewed: z.string(),
    rebased: z.boolean(),
    command: z.string(),
    lines: z.number(),
  }),
]);
export type Choice = z.infer<typeof choiceSchema>;

export type Git = (...args: string[]) => { status: number; stdout: string };

const headSchema = z
  .object({
    oid: z.string(),
    status: z
      .object({
        context: z.object({ state: z.string() }).nullable(),
      })
      .nullable(),
  })
  .nullable()
  .optional();

const timelineSchema = z.object({
  data: z.object({
    repository: z.object({
      pullRequest: z.object({
        timelineItems: z.object({
          nodes: z.array(
            z.object({
              commit: headSchema,
              beforeCommit: headSchema,
              afterCommit: headSchema,
            })
          ),
        }),
      }),
    }),
  }),
});

const FINAL = new Set(["SUCCESS", "FAILURE", "ERROR"]);

const lastReviewedHead = (
  timeline: z.infer<typeof timelineSchema>,
  head: string
): { sha: string; passed: boolean } | undefined => {
  const newestFirst = [
    ...timeline.data.repository.pullRequest.timelineItems.nodes,
  ]
    .reverse()
    .flatMap(({ commit, afterCommit, beforeCommit }) => [
      commit,
      afterCommit,
      beforeCommit,
    ]);
  for (const earlier of newestFirst) {
    const state = earlier?.status?.context?.state;
    if (earlier && earlier.oid !== head && state && FINAL.has(state)) {
      return { sha: earlier.oid, passed: state === "SUCCESS" };
    }
  }
  return undefined;
};

const changedLines = (diff: string): number =>
  diff
    .split("\n")
    .filter((line) => /^[+-]/.test(line) && !/^(\+\+\+|---) /.test(line))
    .length;

const UNMATCHED =
  /^\s*(?:\d+:\s+([0-9a-f]+)\s+<\s+-:|-:\s+-+\s+>\s+\d+:\s+([0-9a-f]+))/;

const rangeDiffLines = (rangeDiff: string, git: Git): number =>
  rangeDiff.split("\n").reduce((total, line) => {
    if (/^ {4}[+-]/.test(line)) return total + 1;
    const unmatched = UNMATCHED.exec(line);
    const sha = unmatched?.[1] ?? unmatched?.[2];
    if (sha === undefined) return total;
    return total + changedLines(git("show", "--format=", sha).stdout);
  }, 0);

const short = (sha: string) => sha.slice(0, 7);

type Delta = { rebased: boolean; command: string; lines: number };
type Range = { sha: string; head: string; base: string; git: Git };

const rangeDiffSince = ({ sha, head, base, git }: Range): Delta | string => {
  const oldBase = git("merge-base", sha, base);
  const newBase = git("merge-base", head, base);
  if (oldBase.status !== 0 || newBase.status !== 0) {
    return `the base \`${short(sha)}\` was reviewed on could not be found`;
  }
  const ranges = [
    `${oldBase.stdout.trim()}..${sha}`,
    `${newBase.stdout.trim()}..${head}`,
  ];
  const rangeDiff = git("range-diff", "--no-color", ...ranges);
  if (rangeDiff.status !== 0) {
    return "git could not compare the rebased commits";
  }
  return {
    rebased: true,
    command: `git range-diff ${ranges.join(" ")}`,
    lines: rangeDiffLines(rangeDiff.stdout, git),
  };
};

const diffSince = ({ sha, head, git }: Range): Delta | string => {
  const diff = git("diff", "--no-color", `${sha}..${head}`);
  if (diff.status !== 0) {
    return `git could not diff \`${short(sha)}\` and this head`;
  }
  return {
    rebased: false,
    command: `git diff ${sha}..${head}`,
    lines: changedLines(diff.stdout),
  };
};

const deltaSince = (range: Range): Delta | string => {
  const { sha, head, base, git } = range;
  if (
    git("cat-file", "-e", `${sha}^{commit}`).status !== 0 &&
    git("fetch", "--quiet", "origin", sha).status !== 0
  ) {
    return `\`${short(sha)}\`, the last head whose review passed, could not be fetched`;
  }
  const ancestor = git("merge-base", "--is-ancestor", sha, head).status;
  if (ancestor > 1) {
    return `git could not say whether \`${short(sha)}\` is in this head's history`;
  }
  const merges = git(
    "rev-list",
    "--merges",
    "--count",
    head,
    `^${sha}`,
    `^${base}`
  );
  if (merges.status !== 0 || merges.stdout.trim() !== "0") {
    return `a merge commit came after \`${short(sha)}\`: a branch is rebased onto its base, not merged with it`;
  }
  return ancestor === 0 ? diffSince(range) : rangeDiffSince(range);
};

export const chooseReview = ({
  timeline,
  head,
  base,
  git,
  check,
}: {
  timeline: unknown;
  head: string;
  base: string;
  git: Git;
  check: () => boolean;
}): Choice => {
  const full = (why: string): Choice => ({ kind: "full", why });
  const parsed = timelineSchema.safeParse(timeline);
  if (!parsed.success) {
    return full("the pull request's history could not be read");
  }
  const reviewed = lastReviewedHead(parsed.data, head);
  if (reviewed === undefined) {
    return full("no earlier head of this pull request has a review verdict");
  }
  const { sha } = reviewed;
  if (!reviewed.passed) {
    return full(`the last review, on \`${short(sha)}\`, did not pass`);
  }
  const delta = deltaSince({ sha, head, base, git });
  if (typeof delta === "string") return full(delta);
  if (delta.lines > DELTA_CAP) {
    return full(
      `the delta since \`${short(sha)}\` changes ${delta.lines} lines, over the cap of ${DELTA_CAP}`
    );
  }
  if (!check()) {
    return full("`npm run check` failed on this head");
  }
  return { kind: "delta", reviewed: sha, ...delta };
};

export const readChoice = (file: string): Choice => {
  try {
    return choiceSchema.parse(JSON.parse(readFileSync(file, "utf8")));
  } catch {
    return { kind: "full", why: "no delta was chosen before the review" };
  }
};

export const whichReviewRan = (choice: Choice, base: string): string =>
  choice.kind === "delta"
    ? `**Delta review** against \`${short(choice.reviewed)}\`, the last head whose review passed: it read \`${choice.command}\` (${choice.lines} changed lines), not the whole pull request.`
    : `**Full review** of the diff against \`${base}\`: ${choice.why}.`;
