import { z } from "zod/v4";

const findingKind = z.enum([
  "stored-format",
  "security",
  "student-facing",
  "other",
]);

export type FindingKind = z.infer<typeof findingKind>;

export const blocks = ({ kind }: { kind: FindingKind }): boolean =>
  kind !== "other";

export const reviewSchema = z
  .strictObject({
    comments: z
      .array(
        z.strictObject({
          axis: z
            .enum(["standards", "spec"])
            .describe("The verdict section the finding belongs to."),
          kind: findingKind.describe(
            "What the finding is about. 'stored-format': how data already stored is written, read back, migrated or deleted. 'security': a secret, a permission, who can read or do what, or a Door line that would merge a one-way pull request without a person. 'student-facing': what a Student sees on the screen. 'other': everything else. The first three block the pull request; 'other' becomes an issue."
          ),
          title: z
            .string()
            .min(1)
            .describe(
              "The finding in a few words, plain text, e.g. 'Server module imports a UI component'."
            ),
          path: z
            .string()
            .min(1)
            .describe("The file, relative to the repository root."),
          line: z
            .number()
            .int()
            .positive()
            .describe(
              "A line in the file as it is now, inside a hunk of the diff against the base. A comment outside the hunks goes into the verdict instead."
            ),
          body: z
            .string()
            .min(1)
            .describe(
              "The finding, in Markdown: the rule or spec line it breaks, why it could not be fixed here, and what to do instead."
            ),
        })
      )
      .describe(
        "One entry per finding you left unfixed, on the first line it concerns. Empty is fine."
      ),
    applied: z
      .array(
        z.strictObject({
          thread: z
            .number()
            .int()
            .positive()
            .describe(
              "The id of an answered thread in /tmp/review-threads.md."
            ),
          commit: z
            .string()
            .regex(/^[0-9a-f]{7,40}$/)
            .nullable()
            .describe(
              "The commit of yours that applies the answer, or null when the answer needs no change to the branch."
            ),
          summary: z
            .string()
            .min(1)
            .describe(
              "One plain sentence saying what you did with the answer, for the person who gave it."
            ),
        })
      )
      .describe(
        "One entry per answered thread you applied. The workflow replies on each thread with it. Empty is fine."
      ),
  })
  .describe("The findings the review left, and the answers it applied.");

export type ReviewComment = z.infer<typeof reviewSchema>["comments"][number];
