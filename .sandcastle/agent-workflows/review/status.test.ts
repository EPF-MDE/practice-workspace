import { describe, expect, it } from "vitest";
import type { FindingKind } from "./review-schema";
import { reviewStatus as statusAfter } from "./status";
import {
  waitingThreads,
  type Reply,
  type Thread,
  type ThreadState,
} from "./threads";

const reviewStatus = (
  written: string | undefined,
  found: { kind: FindingKind }[],
  waiting = waitingThreads([], [])
) => statusAfter(written, found, waiting);

const thread = (id: number, state: ThreadState): Thread => ({
  id,
  path: "src/stop.ts",
  line: 12,
  outdated: false,
  finding: "Who may read it?",
  answers: [],
  state,
});

const replyOn = (id: number): Reply => ({ thread: id, body: "Applied." });

const left = (...kinds: FindingKind[]) => kinds.map((kind) => ({ kind }));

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
    expect(reviewStatus(withChoices, []).state).toBe("success");
    expect(reviewStatus(withChoices, left("security")).state).toBe("failure");
  });

  it("passes a verdict that passes both axes and leaves no finding", () => {
    expect(reviewStatus(verdict("PASS", "PASS"), []).state).toBe("success");
  });

  it("passes a verdict whose only findings left are of the other kind", () => {
    expect(
      reviewStatus(verdict("PASS", "PASS"), left("other", "other")).state
    ).toBe("success");
  });

  it.each(["stored-format", "security", "student-facing"] as const)(
    "fails a verdict that left a %s finding, among others",
    (kind) => {
      expect(
        reviewStatus(verdict("PASS", "PASS"), left("other", kind)).state
      ).toBe("failure");
    }
  );

  it("passes an axis that requests changes when no finding left blocks", () => {
    expect(reviewStatus(verdict("CHANGES REQUESTED", "PASS"), []).state).toBe(
      "success"
    );
    expect(
      reviewStatus(verdict("PASS", "CHANGES REQUESTED"), left("other")).state
    ).toBe("success");
  });
});

describe("the status's description", () => {
  it("tells findings left on a passing verdict from findings left on a failing one", () => {
    const passing = reviewStatus(
      verdict("PASS", "PASS"),
      left("security")
    ).description;

    expect(
      reviewStatus(
        verdict("PASS", "PASS"),
        left("security", "stored-format", "other")
      ).description
    ).toBe(passing);
    expect(
      reviewStatus(verdict("PASS", "CHANGES REQUESTED"), left("security"))
        .description
    ).not.toBe(passing);
    expect(
      reviewStatus(verdict("CHANGES REQUESTED", "PASS"), left("security"))
        .description
    ).not.toBe(passing);
  });

  it("writes every description within the 140 characters GitHub keeps", () => {
    const descriptions = [0, 1, 99].flatMap((count) => {
      const findings = left(...Array<FindingKind>(count).fill("security"));
      return [
        reviewStatus(undefined, findings).description,
        reviewStatus("", findings).description,
        reviewStatus(verdict("PASS", "PASS"), findings).description,
        reviewStatus(verdict("CHANGES REQUESTED", "PASS"), findings)
          .description,
      ];
    });

    for (const description of descriptions) {
      expect(description.length).toBeLessThanOrEqual(140);
    }
  });
});

describe("a verdict the status cannot read", () => {
  it("fails a run with no verdict", () => {
    expect(reviewStatus(undefined, []).state).toBe("failure");
  });

  it("fails a verdict missing an axis", () => {
    expect(reviewStatus("## Standards: PASS\nOne line.\n", []).state).toBe(
      "failure"
    );
  });

  it("fails a verdict whose axis reads neither PASS nor CHANGES REQUESTED", () => {
    expect(reviewStatus(verdict("PASS", "MOSTLY FINE"), []).state).toBe(
      "failure"
    );
  });
});

describe("the threads of earlier reviews", () => {
  const passing = verdict("PASS", "PASS");

  it("fail the status while one is open, with no new finding", () => {
    const { state, description } = reviewStatus(
      passing,
      [],
      waitingThreads([thread(1, "applied"), thread(2, "open")], [])
    );

    expect(state).toBe("failure");
    expect(description).toContain("answer every open thread");
  });

  it.each([[[]], [left("other")]])(
    "fail the status while an answer was not applied, whatever the new finding's kind",
    (found) => {
      const { state, description } = reviewStatus(
        passing,
        found,
        waitingThreads(
          [thread(1, "answered"), thread(2, "answered")],
          [replyOn(1)]
        )
      );

      expect(state).toBe("failure");
      expect(description).toContain("answer again");
    }
  );

  it("let the status pass once every answer is applied", () => {
    expect(
      reviewStatus(
        passing,
        [],
        waitingThreads(
          [thread(1, "answered"), thread(2, "answered"), thread(3, "applied")],
          [replyOn(1), replyOn(2)]
        )
      ).state
    ).toBe("success");
  });

  it("are asked for in at most the 140 characters GitHub keeps", () => {
    for (const state of ["open", "answered"] as const) {
      const threads = Array.from({ length: 99 }, (_, id) => thread(id, state));

      expect(
        reviewStatus(passing, [], waitingThreads(threads, [])).description
          .length
      ).toBeLessThanOrEqual(140);
    }
  });
});
