import { describe, expect, it } from "vitest";
import { issuesToOpen, openedIssues, unreadMentions } from "./issues";
import type { ReviewComment } from "./review-schema";

const finding = (title: string): ReviewComment => ({
  axis: "standards",
  kind: "other",
  title,
  path: "src/stop.ts",
  line: 12,
  body: "Two modules do one thing.",
});

const from = { pullRequest: 7, ticket: 5, commit: "abcdef0123" };

const mentioned = (
  issue: { title: string; body: string | null },
  { login = "factory", pullRequest = false } = {}
) => ({
  event: "cross-referenced",
  source: {
    type: "issue",
    issue: {
      number: 40,
      state: "closed",
      user: { login },
      ...(pullRequest ? { pull_request: {} } : {}),
      ...issue,
    },
  },
});

const [issue] = issuesToOpen([finding("Merge the two modules")], [], from);

describe("the issues a review opens", () => {
  it("name the pull request, the ticket and the line, and hold the finding", () => {
    expect(issue?.title).toBe("Merge the two modules");
    for (const part of ["#7", "#5", "src/stop.ts:12", finding("").body]) {
      expect(issue?.body).toContain(part);
    }
  });

  it("name no ticket when the pull request closes none", () => {
    const [alone] = issuesToOpen([finding("Alone")], [], {
      ...from,
      ticket: undefined,
    });

    expect(alone?.body).toContain("#7");
    expect(alone?.body).not.toContain("ticket");
  });

  it("are found again by the next review, which does not open them twice", () => {
    const opened = openedIssues(
      [{ event: "labeled" }, mentioned(issue ?? { title: "", body: "" })],
      "factory",
      7
    );

    expect(opened).toEqual([
      { number: 40, state: "closed", title: "Merge the two modules" },
    ]);
    expect(
      issuesToOpen(
        [finding("Merge the two modules"), finding("Another")],
        opened,
        from
      ).map(({ title }) => title)
    ).toEqual(["Another"]);
  });

  it("are not taken from another account, another pull request or a plain mention", () => {
    const ours = issue ?? { title: "", body: "" };

    expect(
      openedIssues(
        [
          mentioned(ours, { login: "stranger" }),
          mentioned(ours, { pullRequest: true }),
          mentioned({ title: "See #7", body: null }),
        ],
        "factory",
        7
      )
    ).toEqual([]);
    expect(openedIssues([mentioned(ours)], "factory", 70)).toEqual([]);
  });
});

describe("a mention on the timeline whose shape GitHub changed", () => {
  it("is said to be unread", () => {
    const ours = issue ?? { title: "", body: "" };
    const changed = { event: "cross-referenced", source: { number: 40 } };

    const unread = unreadMentions([
      { event: "labeled" },
      mentioned(ours),
      changed,
    ]);

    expect(unread).toHaveLength(1);
    expect(unread[0]).toContain("source.issue");
  });
});
