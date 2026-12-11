import type { Attempt, Kind } from "./runs";

export const IN_PROGRESS = "agent:in-progress";
export const BLOCKED = "agent:blocked";
export const GRACE_MINUTES = 10;

export type Item = {
  number: number;
  kind: Kind;
  open: boolean;
  labels: string[];
  labelledAt: string | null;
};

export type Verdict =
  | { kind: "leave"; why: string }
  | { kind: "stuck"; died: Attempt | null };

const minutesBetween = (from: string, to: Date): number =>
  (to.getTime() - Date.parse(from)) / 60_000;

const latestFirst = (a: Attempt, b: Attempt): number =>
  Date.parse(b.startedAt) - Date.parse(a.startedAt);

const tookIt = (item: Item, attempts: Attempt[]): Attempt | undefined => {
  const { labelledAt } = item;
  const byStart = [...attempts].sort(latestFirst);
  if (labelledAt === null) return byStart[0];
  return byStart.find(
    ({ startedAt }) => Date.parse(startedAt) <= Date.parse(labelledAt)
  );
};

export const judge = (item: Item, attempts: Attempt[], now: Date): Verdict => {
  if (!item.open || !item.labels.includes(IN_PROGRESS)) {
    return { kind: "leave", why: `not open and ${IN_PROGRESS}` };
  }
  const alive = attempts.find(({ status }) => status !== "completed");
  if (alive !== undefined) {
    return { kind: "leave", why: `run ${alive.run} is ${alive.status}` };
  }
  const died = tookIt(item, attempts);
  const since = died ? (died.endedAt ?? died.startedAt) : item.labelledAt;
  if (since === null) {
    return { kind: "leave", why: "no run, and no time the label went on" };
  }
  if (minutesBetween(since, now) < GRACE_MINUTES) {
    return {
      kind: "leave",
      why: `within ${GRACE_MINUTES} minutes of ${since}`,
    };
  }
  return { kind: "stuck", died: died ?? null };
};
