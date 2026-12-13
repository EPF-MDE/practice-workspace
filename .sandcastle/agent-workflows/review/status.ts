import { blocks, type FindingKind } from "./review-schema";

export type ReviewStatus = {
  state: "success" | "failure";
  description: string;
};

const resultOf = (verdict: string, axis: string): string | undefined =>
  new RegExp(`^## ${axis}: (PASS|CHANGES REQUESTED)\\s*$`, "m").exec(
    verdict
  )?.[1];

const findings = (count: number): string =>
  `${count} finding${count === 1 ? "" : "s"}`;

export const reviewStatus = (
  verdict: string | undefined,
  left: { kind: FindingKind }[]
): ReviewStatus => {
  if (verdict === undefined) {
    return { state: "failure", description: "The review produced no verdict." };
  }
  const results = [resultOf(verdict, "Standards"), resultOf(verdict, "Spec")];
  if (results.includes(undefined)) {
    return {
      state: "failure",
      description:
        "The verdict cannot be read: an axis says neither PASS nor CHANGES REQUESTED.",
    };
  }
  const blocking = left.filter(blocks).length;
  if (blocking === 0) {
    return {
      state: "success",
      description: "The review left no finding that blocks.",
    };
  }
  return {
    state: "failure",
    description: results.includes("CHANGES REQUESTED")
      ? `The verdict requests changes, and the review left ${findings(blocking)} for a person.`
      : "Both axes pass, and the review left findings for a person: answer each on its thread, and the last answer starts the next review.",
  };
};
