import { describe, expect, it } from "vitest";
import { reviewStatus } from "./status";
import {
  answer,
  appliedBy,
  comment,
  finding,
  REVIEWER,
  SHA,
} from "./fake-review-threads";
import {
  answerAsksForReview,
  answerReviewDidNotRead,
  canAnswer,
  reviewThreads,
} from "./threads";

const people = {
  reviewer: REVIEWER,
  author: "author",
  writers: ["instructor", "factory"],
};

describe("canAnswer", () => {
  it("takes the author's and a writer's reply", () => {
    expect(canAnswer(people)(answer(2, 1, "author"))).toBe(true);
    expect(canAnswer(people)(answer(2, 1, "instructor"))).toBe(true);
  });

  it("takes neither a stranger's reply, nor a bot's, nor the review's applied reply", () => {
    const applied = appliedBy([finding(1), answer(2, 1)], people, {
      thread: 1,
      id: 3,
    });

    expect(canAnswer(people)(answer(2, 1, "stranger"))).toBe(false);
    expect(
      canAnswer(people)(
        comment({
          id: 2,
          body: "Done.",
          login: "dependabot",
          to: 1,
          type: "Bot",
        })
      )
    ).toBe(false);
    expect(canAnswer(people)(applied)).toBe(false);
  });
});

describe("an answer on a finding's thread", () => {
  it("asks for the review when it is the last answer", () => {
    const comments = [finding(1), finding(2), answer(3, 1), answer(4, 2)];

    expect(answerAsksForReview(comments, people, 4).ask).toBe(true);
  });

  it("asks for nothing while another finding's thread is open", () => {
    const comments = [finding(1), finding(2), answer(3, 1)];

    expect(answerAsksForReview(comments, people, 3).ask).toBe(false);
  });

  it("asks for nothing when it is the review's applied reply", () => {
    const answered = [finding(1), finding(2), answer(3, 1), answer(4, 2)];
    const comments = [
      ...answered,
      appliedBy(answered, people, { thread: 1, id: 5 }),
    ];

    expect(answerAsksForReview(comments, people, 5).ask).toBe(false);
  });

  it("asks for nothing when it is a new finding, not a reply", () => {
    const comments = [finding(1), answer(2, 1), finding(3)];

    expect(answerAsksForReview(comments, people, 3).ask).toBe(false);
  });

  it("asks for nothing when it comes from neither the author nor a writer", () => {
    const comments = [finding(1), answer(2, 1, "stranger")];

    expect(answerAsksForReview(comments, people, 2).ask).toBe(false);
  });

  it("asks for nothing when it replies to no finding", () => {
    const comments = [
      finding(1),
      answer(2, 1),
      comment({ id: 3, body: "A note.", login: "author" }),
      answer(4, 3),
    ];

    expect(answerAsksForReview(comments, people, 4).ask).toBe(false);
  });
});

describe("an answer that asks for no change", () => {
  it("leaves its thread applied, and the review passes with no finding left", () => {
    const answered = [finding(1), answer(2, 1)];
    const comments = [
      ...answered,
      appliedBy(answered, people, { thread: 1, id: 3 }),
    ];

    expect(reviewThreads(comments, people)[0]?.state).toBe("applied");
    expect(
      reviewStatus("## Standards: PASS\nFine.\n\n## Spec: PASS\nMet.\n", 0)
        .state
    ).toBe("success");
  });
});

describe("an answer sent while a review ran", () => {
  it("asks for the next review when the review did not read it", () => {
    const read = [finding(1), finding(2), answer(3, 1)];
    const comments = [...read, answer(4, 2)];

    expect(answerReviewDidNotRead(comments, people, read).ask).toBe(true);
  });

  it("asks for nothing when the review read every answer", () => {
    const read = [finding(1), answer(2, 1)];
    const comments = [
      ...read,
      appliedBy(read, people, { thread: 1, id: 3, commit: SHA }),
    ];

    expect(answerReviewDidNotRead(comments, people, read).ask).toBe(false);
  });

  it("leaves a thread answered, and asks again, when its answer was replaced while the review applied the earlier one", () => {
    const read = [finding(1), answer(2, 1)];
    const replaced = [...read, answer(3, 1)];
    const comments = [
      ...replaced,
      appliedBy(read, people, { thread: 1, id: 4, commit: SHA }),
    ];

    expect(reviewThreads(comments, people)[0]?.state).toBe("answered");
    expect(answerReviewDidNotRead(comments, people, read).ask).toBe(true);
  });

  it("reads a reply from before replies named their answer as applying every answer before it", () => {
    const comments = [
      finding(1),
      answer(2, 1),
      comment({
        id: 3,
        body: "Applied.\n\n<!-- agent-review: applied -->",
        login: "factory",
        to: 1,
      }),
    ];

    expect(reviewThreads(comments, people)[0]?.state).toBe("applied");
  });
});
