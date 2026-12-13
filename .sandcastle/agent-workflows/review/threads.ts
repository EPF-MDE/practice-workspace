import { z } from "zod/v4";
import type { reviewSchema } from "./review-schema";

export const APPLIED_MARKER = "<!-- agent-review: applied -->";

const answerMarker = (answer: number | string): string =>
  `<!-- agent-review: answer ${answer} -->`;

const ANSWER_MARKER = new RegExp(answerMarker("(\\d+)"));

const reviewCommentSchema = z.object({
  id: z.number(),
  in_reply_to_id: z.number().nullish(),
  user: z.object({ login: z.string(), type: z.string() }).nullable(),
  path: z.string(),
  line: z.number().nullish(),
  original_line: z.number().nullish(),
  body: z.string(),
  created_at: z.string(),
});

type GitHubComment = z.infer<typeof reviewCommentSchema>;

export type ThreadState = "open" | "answered" | "applied";

export type Answer = { id: number; by: string; at: string; body: string };

export type Thread = {
  id: number;
  path: string;
  line: number | null;
  outdated: boolean;
  finding: string;
  answers: Answer[];
  state: ThreadState;
};

export type People = { reviewer: string; author: string; writers: string[] };

const byReviewer =
  ({ reviewer }: People) =>
  ({ user }: GitHubComment): boolean =>
    user?.login === reviewer;

const isAppliedReply =
  (people: People) =>
  (comment: GitHubComment): boolean =>
    byReviewer(people)(comment) && comment.body.includes(APPLIED_MARKER);

export const canAnswer =
  (people: People) =>
  (comment: GitHubComment): boolean => {
    const { user } = comment;
    return (
      user !== null &&
      user.type !== "Bot" &&
      !isAppliedReply(people)(comment) &&
      (user.login === people.author || people.writers.includes(user.login))
    );
  };

const lastAnswerApplied = (reply: GitHubComment): number => {
  const named = ANSWER_MARKER.exec(reply.body)?.[1];
  return named === undefined ? reply.id - 1 : Number(named);
};

const stateOf = (
  answers: GitHubComment[],
  applied: GitHubComment[]
): ThreadState => {
  const lastAnswer = answers.at(-1);
  if (!lastAnswer) return "open";
  return applied.some((reply) => lastAnswerApplied(reply) >= lastAnswer.id)
    ? "applied"
    : "answered";
};

const parseComments = (comments: unknown): GitHubComment[] =>
  [...z.array(reviewCommentSchema).parse(comments)].sort((a, b) => a.id - b.id);

export const reviewThreads = (comments: unknown, people: People): Thread[] => {
  const all = parseComments(comments);
  const repliesTo = (root: GitHubComment) =>
    all.filter(({ in_reply_to_id }) => in_reply_to_id === root.id);

  return all
    .filter(
      (comment) => comment.in_reply_to_id == null && byReviewer(people)(comment)
    )
    .map((root) => {
      const replies = repliesTo(root);
      const answers = replies.filter(canAnswer(people));
      const applied = replies.filter(isAppliedReply(people));
      return {
        id: root.id,
        path: root.path,
        line: root.line ?? root.original_line ?? null,
        outdated: root.line == null,
        finding: root.body,
        answers: answers.map(({ id, user, created_at, body }) => ({
          id,
          by: user?.login ?? "",
          at: created_at,
          body,
        })),
        state: stateOf(answers, applied),
      };
    });
};

const quote = (text: string): string =>
  text
    .trim()
    .split("\n")
    .map((line) => (line ? `> ${line}` : ">"))
    .join("\n");

const threadMarkdown = (thread: Thread): string =>
  [
    `## Thread ${thread.id}: ${thread.state}`,
    "",
    `\`${thread.path}:${thread.line ?? "?"}\`${thread.outdated ? ", on a line the branch has since changed" : ""}`,
    "",
    "The finding:",
    "",
    quote(thread.finding),
    ...thread.answers.flatMap(({ by, at, body }) => [
      "",
      `Answered by ${by}, ${at}:`,
      "",
      quote(body),
    ]),
  ].join("\n");

export const threadsMarkdown = (threads: Thread[]): string =>
  threads.length === 0
    ? "This pull request has no earlier review threads.\n"
    : `${threads.map(threadMarkdown).join("\n\n")}\n`;

export type Applied = z.infer<typeof reviewSchema>["applied"][number];

export type Reply = { thread: number; body: string };

export const repliesToAnswers = (
  applied: Applied[],
  threads: Thread[],
  runCommits: string[]
): { replies: Reply[]; refused: string[] } => {
  const answered = new Set(
    threads.filter(({ state }) => state === "answered").map(({ id }) => id)
  );
  const replies: Reply[] = [];
  const refused: string[] = [];

  const lastAnswer = new Map(
    threads.map(({ id, answers }) => [id, answers.at(-1)?.id])
  );

  for (const { thread, commit, summary } of applied) {
    const answer = lastAnswer.get(thread);
    if (!answered.has(thread) || answer === undefined) {
      refused.push(`Thread ${thread} has no answer left to apply.`);
      continue;
    }
    const full =
      commit === null ? null : runCommits.find((sha) => sha.startsWith(commit));
    if (full === undefined) {
      refused.push(
        `Thread ${thread}: ${commit} is not a commit of this review.`
      );
      continue;
    }
    answered.delete(thread);
    const head = full
      ? `Applied in ${full}: ${summary}`
      : `Read, and nothing to change: ${summary}`;
    replies.push({
      thread,
      body: `${head}\n\n${APPLIED_MARKER}\n${answerMarker(answer)}`,
    });
  }

  return { replies, refused };
};

export type Waiting = { open: number; unapplied: number };

export const waitingThreads = (
  threads: Thread[],
  replies: Reply[]
): Waiting => {
  const replied = new Set(replies.map(({ thread }) => thread));
  return {
    open: threads.filter(({ state }) => state === "open").length,
    unapplied: threads.filter(
      ({ id, state }) => state === "answered" && !replied.has(id)
    ).length,
  };
};

export type Ask = { ask: boolean; why: string };

const asked = (threads: Thread[]): Ask => {
  const open = threads.filter(({ state }) => state === "open").length;
  const answered = threads.filter(({ state }) => state === "answered").length;
  if (open > 0) {
    return { ask: false, why: `${open} finding's thread still open` };
  }
  if (answered === 0) return { ask: false, why: "no answer left to apply" };
  return {
    ask: true,
    why: `no finding's thread open, and ${answered} answered`,
  };
};

export const answerAsksForReview = (
  comments: unknown,
  people: People,
  commentId: number
): Ask => {
  const comment = parseComments(comments).find(({ id }) => id === commentId);
  if (comment === undefined) {
    return { ask: false, why: `comment ${commentId} is not on a thread` };
  }
  if (!canAnswer(people)(comment)) {
    return { ask: false, why: `comment ${commentId} is not an answer` };
  }
  const threads = reviewThreads(comments, people);
  if (!threads.some(({ id }) => id === comment.in_reply_to_id)) {
    return { ask: false, why: `comment ${commentId} answers no finding` };
  }
  return asked(threads);
};

export const answerReviewDidNotRead = (
  comments: unknown,
  people: People,
  read: unknown
): Ask => {
  const readIds = new Set(parseComments(read).map(({ id }) => id));
  const unread = reviewThreads(comments, people).filter(
    ({ state, answers }) =>
      state === "answered" && answers.some(({ id }) => !readIds.has(id))
  );
  return unread.length === 0
    ? { ask: false, why: "the review read every answer" }
    : {
        ask: true,
        why: `thread ${unread.map(({ id }) => id).join(", ")} answered while the review ran`,
      };
};
