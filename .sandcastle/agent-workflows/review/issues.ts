import { z } from "zod/v4";
import type { ReviewComment } from "./review-schema";

const marker = (pullRequest: number): string =>
  `<!-- agent-review: a finding on #${pullRequest} -->`;

const mentionSchema = z.object({
  event: z.literal("cross-referenced"),
  source: z.object({
    issue: z.object({
      number: z.number(),
      state: z.string(),
      title: z.string(),
      body: z.string().nullish(),
      user: z.object({ login: z.string() }).nullable(),
      pull_request: z.unknown().optional(),
    }),
  }),
});

export type OpenedIssue = { number: number; state: string; title: string };

export const openedIssues = (
  timeline: unknown,
  reviewer: string,
  pullRequest: number
): OpenedIssue[] =>
  z
    .array(z.unknown())
    .parse(timeline)
    .flatMap((event) => {
      const mention = mentionSchema.safeParse(event);
      return mention.success ? [mention.data.source.issue] : [];
    })
    .filter(
      ({ user, pull_request, body }) =>
        user?.login === reviewer &&
        pull_request === undefined &&
        (body ?? "").includes(marker(pullRequest))
    )
    .map(({ number, state, title }) => ({ number, state, title }));

const crossReferenced = z.object({ event: z.literal("cross-referenced") });

export const unreadMentions = (timeline: unknown): string[] =>
  z
    .array(z.unknown())
    .parse(timeline)
    .filter((event) => crossReferenced.safeParse(event).success)
    .flatMap((event) => {
      const { error } = mentionSchema.safeParse(event);
      return error === undefined ? [] : [z.prettifyError(error)];
    });

export const openedIssuesMarkdown = (opened: OpenedIssue[]): string =>
  opened.length === 0
    ? "No earlier review of this pull request opened an issue.\n"
    : opened
        .map(
          ({ number, state, title }) => `- #${number} (${state}): ${title}\n`
        )
        .join("");

export type IssueToOpen = { title: string; body: string };

export const issuesToOpen = (
  findings: ReviewComment[],
  opened: OpenedIssue[],
  from: { pullRequest: number; ticket: number | undefined; commit: string }
): IssueToOpen[] => {
  const known = new Set(opened.map(({ title }) => title));
  const ticket = from.ticket === undefined ? "" : ` (ticket #${from.ticket})`;
  return findings
    .filter(({ title }) => !known.has(title))
    .map(({ title, path, line, body }) => ({
      title,
      body: [
        `The review of #${from.pullRequest}${ticket} left this finding. It does not block the pull request.`,
        `At \`${path}:${line}\`, on ${from.commit}:`,
        body,
        marker(from.pullRequest),
      ].join("\n\n"),
    }));
};
