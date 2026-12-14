import { execFileSync } from "node:child_process";
import * as fs from "node:fs";
import * as path from "node:path";
import * as sandcastle from "@ai-hero/sandcastle";
import { noSandbox } from "@ai-hero/sandcastle/sandboxes/no-sandbox";
import { z } from "zod/v4";
import { claudeAgent, required, writeJson } from "../shared/common";
import { extractionPrompt } from "../shared/extraction-prompt";
import { CHOICE_FILE, readChoice, whichReviewRan } from "./delta";
import { diffLines } from "./diff-lines";
import { FINISHED_SIGNAL, runReviewAgent } from "./finished";
import {
  issuesToOpen,
  openedIssues,
  openedIssuesMarkdown,
  unreadMentions,
} from "./issues";
import { addLeftFindings } from "./left-findings";
import { blocks, reviewSchema } from "./review-schema";
import { reviewStatus } from "./status";
import {
  repliesToAnswers,
  reviewThreads,
  threadsMarkdown,
  waitingThreads,
} from "./threads";

const BASE_REF = required("BASE_REF");
const FIX_IS_DONE_WHEN =
  process.env.DOCS_ONLY === "true"
    ? "This pull request only changes docs, so this run installed no browser: do not run `npm run check`, whose browser tests cannot start here. The `check` workflow runs it on the pull request. A fix is done when the hook accepts its commit."
    : "Before you write your verdict, run `npm run check`, even with no finding of your own, and fix each failure as a finding. A fix is done when `npm run check` passes and the hook accepts its commit.";
const VERDICT = "/tmp/review-verdict.md";
const choice = readChoice(CHOICE_FILE);
const SCOPE =
  choice.kind === "delta"
    ? `This is a **delta review**. The last review of this pull request passed on \`${choice.reviewed}\`, and the pull request changed only a little since: ${choice.rebased ? "it was rebased onto its base, perhaps with conflicts resolved, perhaps with commits added" : "commits were added on top of it"}. Read what changed with \`${choice.command}\`${choice.rebased ? " (a commit marked `<` or `>` there has no patch of its own: read it with `git show`)" : ""}. That delta is what both axes review, and their question is narrower: is this conflict resolution or fix faithful to both sides, the pull request's and its base's, and does it break a standard? Tell both axes so. The diff against the fixed point is context, for what the delta touches: leave no finding on a line the delta did not change, unless the delta breaks it. \`npm run check\` already passed on this head.`
    : "This is a **full review**: read the whole pull request.";

const git = (...args: string[]): string =>
  execFileSync("git", args, { encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });
const readJson = (file: string): unknown =>
  JSON.parse(fs.readFileSync(file, "utf8"));

const start = git("rev-parse", "HEAD").trim();
const reviewer = fs.readFileSync("/tmp/review-reviewer.txt", "utf8").trim();
const pullRequest = Number(required("PR_NUMBER"));
const mentions = readJson("/tmp/review-mentions.json");
for (const reason of unreadMentions(mentions)) {
  console.error(`A mention on the timeline was not read: ${reason}`);
}
const opened = openedIssues(mentions, reviewer, pullRequest);
fs.writeFileSync("/tmp/review-issues.md", openedIssuesMarkdown(opened));
const threads = reviewThreads(readJson("/tmp/review-thread-comments.json"), {
  reviewer,
  author: required("PR_AUTHOR"),
  writers: z.array(z.string()).parse(readJson("/tmp/review-writers.json")),
});
fs.writeFileSync("/tmp/review-threads.md", threadsMarkdown(threads));

const result = await runReviewAgent({
  name: "review",
  agent: claudeAgent(),
  sandbox: noSandbox(),
  logging: { type: "stdout" },
  promptFile: path.join(import.meta.dirname, "prompt.md"),
  promptArgs: {
    PR_NUMBER: required("PR_NUMBER"),
    BRANCH: required("BRANCH"),
    BASE_REF,
    FIX_IS_DONE_WHEN,
    SCOPE,
    FINISHED_SIGNAL,
  },
  output: sandcastle.Output.object({ tag: "comments", schema: reviewSchema }),
  extractionPrompt: extractionPrompt("comments", reviewSchema),
});

const hunks = diffLines(git("diff", `origin/${BASE_REF}...HEAD`));
const { comments: found, applied }: z.infer<typeof reviewSchema> =
  result.output;
const inDiff = ({ path: file, line }: { path: string; line: number }) =>
  hunks.get(file)?.has(line) ?? false;
const blocking = found.filter(blocks);
const posted = blocking.filter(inDiff);
const dropped = blocking.filter((comment) => !inDiff(comment));
for (const { path: file, line } of dropped) {
  console.error(
    `${file}:${line} is not in the diff: the finding goes in the verdict.`
  );
}

const written = fs.existsSync(VERDICT)
  ? fs.readFileSync(VERDICT, "utf8")
  : undefined;
const verdict = `${whichReviewRan(choice, `origin/${BASE_REF}`)}\n\n${
  written ??
  "The review run produced no verdict. See the logs. Re-add `agent:review` to retry.\n"
}`;
fs.writeFileSync(VERDICT, addLeftFindings(verdict, posted, dropped));

const runCommits = git("rev-list", `${start}..HEAD`)
  .split("\n")
  .filter(Boolean);
const { replies, refused } = repliesToAnswers(applied, threads, runCommits);
for (const reason of refused) console.error(`No reply: ${reason}`);
writeJson("review-replies.json", replies);

writeJson(
  "review-status.json",
  reviewStatus(written, found, waitingThreads(threads, replies))
);

const ticket = fs.readFileSync("/tmp/review-ticket.txt", "utf8").trim();
writeJson(
  "review-issues.json",
  issuesToOpen(
    found.filter((comment) => !blocks(comment)),
    opened,
    {
      pullRequest,
      ticket: ticket === "" ? undefined : Number(ticket),
      commit: git("rev-parse", "HEAD").trim(),
    }
  )
);

writeJson("review-left.json", [
  ...posted.map((comment) => ({ ...comment, inline: true })),
  ...dropped.map((comment) => ({ ...comment, inline: false })),
]);

writeJson("review-comments.json", {
  commit_id: git("rev-parse", "HEAD").trim(),
  event: "COMMENT",
  body: "The findings this review left for you, on their lines. The verdict is in its own comment.",
  comments: posted.map(({ path: file, line, body }) => ({
    path: file,
    line,
    body,
    side: "RIGHT",
  })),
});
