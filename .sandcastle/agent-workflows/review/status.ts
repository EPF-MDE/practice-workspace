export type ReviewStatus = {
  state: "success" | "failure";
  description: string;
};

const passes = (verdict: string, axis: string): boolean =>
  new RegExp(`^## ${axis}: PASS\\s*$`, "m").test(verdict);

const findings = (count: number): string =>
  `${count} finding${count === 1 ? "" : "s"}`;

export const reviewStatus = (
  verdict: string | undefined,
  findingsLeft: number
): ReviewStatus => {
  if (verdict === undefined) {
    return { state: "failure", description: "The review produced no verdict." };
  }
  if (!passes(verdict, "Standards") || !passes(verdict, "Spec")) {
    return {
      state: "failure",
      description:
        findingsLeft > 0
          ? `The verdict requests changes, and the review left ${findings(findingsLeft)} for a person.`
          : "The verdict requests changes.",
    };
  }
  if (findingsLeft > 0) {
    return {
      state: "failure",
      description:
        "Both axes pass, and the review left findings for a person: answer each on its thread, and the last answer starts the next review.",
    };
  }
  return {
    state: "success",
    description: "Both axes pass, and the review left no finding.",
  };
};
