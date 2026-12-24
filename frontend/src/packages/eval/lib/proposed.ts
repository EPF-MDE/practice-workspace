import type { PointOut, Verdict } from "@/client";

const VERDICT_IN_WORDS: Record<Verdict, string> = {
  yes: "yes",
  "not-yet": "not yet",
};

export function inWords({
  level,
  verdict,
}: Pick<PointOut, "level" | "verdict">) {
  return verdict ? `justified: ${VERDICT_IN_WORDS[verdict]}` : (level ?? "");
}

export function proposed(point: PointOut) {
  return point.pending ? "proposal pending" : inWords(point);
}
