import { describe, expect, it } from "vitest";
import { reviewStatus } from "./status";

const verdict = (standards: string, spec: string) =>
  `## Standards: ${standards}\nOne line.\n\n## Spec: ${spec}\nMet.\n\n## Rules this review wanted and could not find\n- None.\n`;

const withChoices = [
  "## Standards: PASS",
  "One line.",
  "",
  "## Spec: PASS",
  "Met.",
  "",
  "## Choices this review made",
  "- Kept the branch's two entry points, no commit; rejected one entry point.",
  "",
  "## Rules this review wanted and could not find",
  "- None.",
  "",
].join("\n");

describe("reviewStatus", () => {
  it("reads a verdict that lists the choices the review made", () => {
    expect(reviewStatus(withChoices, 0).state).toBe("success");
    expect(reviewStatus(withChoices, 1).state).toBe("failure");
  });

  it("passes a verdict that passes both axes and leaves no finding", () => {
    expect(reviewStatus(verdict("PASS", "PASS"), 0).state).toBe("success");
  });

  it("fails a verdict that requests changes on either axis", () => {
    expect(reviewStatus(verdict("CHANGES REQUESTED", "PASS"), 0).state).toBe(
      "failure"
    );
    expect(reviewStatus(verdict("PASS", "CHANGES REQUESTED"), 0).state).toBe(
      "failure"
    );
  });

  it("fails a passing verdict that still left a finding", () => {
    expect(reviewStatus(verdict("PASS", "PASS"), 2).state).toBe("failure");
  });

  it("tells findings left on a passing verdict from findings left on a failing one", () => {
    const passing = reviewStatus(verdict("PASS", "PASS"), 1).description;

    expect(reviewStatus(verdict("PASS", "PASS"), 3).description).toBe(passing);
    expect(
      reviewStatus(verdict("PASS", "CHANGES REQUESTED"), 1).description
    ).not.toBe(passing);
    expect(
      reviewStatus(verdict("CHANGES REQUESTED", "PASS"), 1).description
    ).not.toBe(passing);
  });

  it("writes every description within the 140 characters GitHub keeps", () => {
    const descriptions = [0, 1, 99].flatMap((left) => [
      reviewStatus(undefined, left).description,
      reviewStatus(verdict("PASS", "PASS"), left).description,
      reviewStatus(verdict("CHANGES REQUESTED", "PASS"), left).description,
    ]);

    for (const description of descriptions) {
      expect(description.length).toBeLessThanOrEqual(140);
    }
  });

  it("fails a run with no verdict", () => {
    expect(reviewStatus(undefined, 0).state).toBe("failure");
  });

  it("fails a verdict missing an axis", () => {
    expect(reviewStatus("## Standards: PASS\nOne line.\n", 0).state).toBe(
      "failure"
    );
  });
});
