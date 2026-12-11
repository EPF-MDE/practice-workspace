import { describe, expect, it } from "vitest";
import { commentOn } from "./comment";

const died = {
  run: 48766009506,
  url: "https://github.com/o/r/actions/runs/48766009506",
  trigger: "agent:review",
  status: "completed",
  conclusion: "failure",
  startedAt: "2026-12-11T10:00:00Z",
  endedAt: "2026-12-11T10:40:00Z",
};

describe("the comment on an item the sweep marks blocked", () => {
  it("links the run that died and names the label to re-add", () => {
    const comment = commentOn({ kind: "pull request" }, died);

    expect(comment).toContain(`(${died.url})`);
    expect(comment).toContain("failure");
    expect(comment).toContain("`agent:review`");
  });

  it("names the labels that start a run on that kind of item when no run was found", () => {
    const onAnIssue = commentOn({ kind: "issue" }, null);
    const onAPullRequest = commentOn({ kind: "pull request" }, null);

    expect(onAnIssue).toContain("`agent:implement`");
    expect(onAnIssue).toContain("`agent:explore`");
    expect(onAnIssue).not.toContain("`agent:review`");
    expect(onAPullRequest).toContain("`agent:review`");
    expect(onAPullRequest).toContain("`agent:rebase`");
  });

  it("is tagged, so the next run on a ticket leaves it out of the ticket", () => {
    expect(commentOn({ kind: "issue" }, died)).toContain(
      "<!-- factory:status -->"
    );
  });
});
