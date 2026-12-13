import { repliesToAnswers, reviewThreads } from "./threads";

export const people = {
  reviewer: "factory",
  author: "author",
  writers: ["writer", "factory"],
};

export type Comment = {
  id: number;
  in_reply_to_id?: number;
  user: { login: string; type: string };
  path: string;
  line: number;
  body: string;
  created_at: string;
};

export const comment = ({
  id,
  body,
  login = "author",
  to,
  type = "User",
}: {
  id: number;
  body: string;
  login?: string;
  to?: number;
  type?: string;
}): Comment => ({
  id,
  ...(to === undefined ? {} : { in_reply_to_id: to }),
  user: { login, type },
  path: "src/stop.ts",
  line: 12,
  body,
  created_at: `2026-12-13T12:${String(id % 60).padStart(2, "0")}:00Z`,
});

export const finding = (id: number): Comment =>
  comment({
    id,
    body: "Which of the two stops comes first?",
    login: "factory",
  });

export const answer = (id: number, to: number, login = "author"): Comment =>
  comment({ id, body: "Keep it as it is.", login, to });

export const SHA = "abcdef0123456789abcdef0123456789abcdef01";

export const appliedBy = (
  comments: Comment[],
  {
    thread,
    id,
    commit = null,
  }: { thread: number; id: number; commit?: string | null }
): Comment => {
  const { replies } = repliesToAnswers(
    [{ thread, commit: commit?.slice(0, 7) ?? null, summary: "Done." }],
    reviewThreads(comments, people),
    commit === null ? [] : [commit]
  );
  const body = replies[0]?.body;
  if (body === undefined) throw new Error(`No reply on thread ${thread}.`);
  return comment({ id, body, login: "factory", to: thread });
};
