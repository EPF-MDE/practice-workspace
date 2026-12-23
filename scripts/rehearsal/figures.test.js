import { expect, test } from "vitest";
import { batchIn, delays, median } from "./figures.js";

test("a batch is read from the line the command prints", () => {
  const line =
    "Answers read: 16 in 41 s; tokens: 9000 in, 2100 out; Proposals kept: 15";

  expect(batchIn(line, 60)).toEqual({
    size: 16,
    seconds: 41,
    tokensIn: 9000,
    tokensOut: 2100,
    kept: 15,
    endedAt: 60,
    lentAt: 19,
  });
  expect(batchIn("Stopped", 60)).toBeNull();
});

test("the median of an even count is between the two in the middle", () => {
  expect(median([9, 1, 5])).toBe(5);
  expect(median([10, 1, 5, 2])).toBe(3.5);
});

test("a delay splits between waiting, Claude and the pace, batch by batch in the order shown", () => {
  const batches = [
    { kept: 1, seconds: 10, lentAt: 2, endedAt: 12 },
    { kept: 2, seconds: 20, lentAt: 12, endedAt: 32 },
  ];
  const answers = [
    { name: "last", sentAt: 1, shownAt: 36 },
    { name: "first", sentAt: 0, shownAt: 13 },
    { name: "second", sentAt: 1, shownAt: 33 },
  ];

  const found = delays(answers, batches);

  expect(found.map(({ name }) => name)).toEqual(["first", "second", "last"]);
  expect(found[0]).toMatchObject({
    total: 13,
    waiting: 2,
    claude: 10,
    pace: 1,
  });
  expect(found[2]).toMatchObject({
    total: 35,
    waiting: 11,
    claude: 20,
    pace: 4,
  });
});
