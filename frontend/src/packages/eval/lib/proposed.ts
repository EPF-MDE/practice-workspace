import type { PointOut, Verdict } from "@/client";

const VERDICT_IN_WORDS: Record<Verdict, string> = {
  yes: "yes",
  "not-yet": "not yet",
};

export function judged(verdict: Verdict) {
  return `justified: ${VERDICT_IN_WORDS[verdict]}`;
}

export function proposed(point: PointOut) {
  if (point.pending) return "proposal pending";
  if (point.verdict) return judged(point.verdict);
  return point.level ?? "";
}
