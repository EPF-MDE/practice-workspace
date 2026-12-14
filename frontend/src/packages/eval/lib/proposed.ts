import type { PointOut, Verdict } from "@/client";

const VERDICT_IN_WORDS: Record<Verdict, string> = {
  yes: "yes",
  "not-yet": "not yet",
};

export function judged(type: PointOut["type"], verdict: Verdict) {
  const towards =
    type === "changed-constraint" ? "towards the top Band" : "justified";
  return `${towards}: ${VERDICT_IN_WORDS[verdict]}`;
}

export function proposed(point: PointOut) {
  if (point.pending) return "proposal pending";
  if (point.verdict) return judged(point.type, point.verdict);
  return point.level ?? "";
}
