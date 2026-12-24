import type { ReactNode } from "react";
import type { AgainstCriterion, AnsweredQuestionOut } from "@/client";
import { Proposal } from "./Proposal";
import { inWords } from "./proposed";

export function CriterionSides({
  answered,
  withLink,
}: {
  answered: AnsweredQuestionOut;
  withLink: boolean;
}) {
  const { point, criterion, proposal } = answered;
  const proposedSide = answered.against_criterion ?? "meets";
  const ifOn = (side: AgainstCriterion) =>
    proposal &&
    side === proposedSide && (
      <Proposal proposal={proposal} withLink={withLink} />
    );
  return (
    <div
      className="flex flex-col gap-2 text-sm"
      data-testid="detail-criterion-sides"
    >
      <div className="grid divide-y rounded-md border md:grid-cols-3 md:divide-x md:divide-y-0">
        <Side side="falls-short" title="Falls short of the criterion">
          {ifOn("falls-short")}
        </Side>
        <Side
          side="meets"
          title={
            criterion ? `Criterion: “${inWords(criterion)}”` : "No criterion"
          }
        >
          <p>
            {criterion?.expectation ??
              "The question holds no expectation for the level it aims at."}
          </p>
          {ifOn("meets")}
        </Side>
        <Side side="goes-beyond" title="Goes beyond the criterion">
          {ifOn("goes-beyond")}
        </Side>
      </div>
      {point.pending && <p className="italic">AI's proposal: pending</p>}
      {point.follow_up_pending && (
        <p className="italic">
          AI's proposal on the answer to the follow-up: pending
        </p>
      )}
    </div>
  );
}

function Side({
  side,
  title,
  children,
}: {
  side: AgainstCriterion;
  title: string;
  children: ReactNode;
}) {
  return (
    <section
      className={`flex flex-col gap-2 p-3 ${side === "meets" ? "bg-muted" : ""}`}
      data-side={side}
    >
      <h4 className="font-medium">{title}</h4>
      {children}
    </section>
  );
}
