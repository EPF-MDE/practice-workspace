const BATCH =
  /^Answers read: (\d+) in (\d+) s; tokens: (\d+) in, (\d+) out; Proposals kept: (\d+)$/;

export const batchIn = (line, endedAt) => {
  const found = BATCH.exec(line);
  if (!found) return null;
  const [size, seconds, tokensIn, tokensOut, kept] = found
    .slice(1)
    .map((digits) => Number.parseInt(digits, 10));
  return {
    size,
    seconds,
    tokensIn,
    tokensOut,
    kept,
    endedAt,
    lentAt: endedAt - seconds,
  };
};

export const median = (numbers) => {
  const sorted = numbers.toSorted((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 1
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;
};

export const delays = (answers, batches) => {
  const batchOfEach = batches.flatMap((batch) =>
    Array.from({ length: batch.kept }, () => batch)
  );
  return answers
    .toSorted((a, b) => a.shownAt - b.shownAt)
    .map((answer, index) => {
      const total = answer.shownAt - answer.sentAt;
      const batch = batchOfEach[index];
      if (!batch) return { ...answer, total };
      return {
        ...answer,
        total,
        waiting: batch.lentAt - answer.sentAt,
        claude: batch.seconds,
        pace: answer.shownAt - batch.endedAt,
      };
    });
};
