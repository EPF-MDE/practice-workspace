import type { UseQueryResult } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useEffect, useRef, useState } from "react";
import type { CompetencyOut, CompetencyPage, StepOut } from "@/client";
import { Button } from "@/components/ui/button";
import { EvidencePanelView } from "@/packages/evidence/EvidencePanel";
import { closingStep, pointBlocks, transferSteps } from "../progress";
import { QuestionForm } from "../QuestionField";
import { PlanSent, StepLink, TransferSent } from "./SentWork";

type Props = {
  studentId: number;
  competency: CompetencyOut;
  page: UseQueryResult<CompetencyPage>;
};

function MissingWork({
  studentId,
  page,
  step,
}: {
  studentId: number;
  page: CompetencyPage;
  step: StepOut;
}) {
  const field = useRef<HTMLDivElement>(null);
  useEffect(() => field.current?.querySelector("textarea")?.focus(), []);
  return (
    <div ref={field} className="border-t pt-3">
      <p>
        {page.closed
          ? `The workspace closed on ${new Date(page.closes_at).toLocaleString()}: questions can no longer be sent.`
          : "Say what is missing and where it is. The Instructor reads it."}
      </p>
      <QuestionForm
        studentId={studentId}
        competency={page.competency}
        step={step}
        closed={page.closed}
      />
    </div>
  );
}

function EvidenceFound({ studentId, competency, page }: Props) {
  const [asking, setAsking] = useState(false);
  const steps = page.data?.steps ?? [];
  const closing = closingStep(steps);
  const step = closing ?? steps.at(-1);
  return (
    <EvidencePanelView
      competency={competency.id}
      points={closing ? pointBlocks(closing) : []}
      shows={{
        by: "summary",
        detailLink: closing && page.data && (
          <StepLink page={page.data} step={closing}>
            See it point by point, in “{closing.title}”
          </StepLink>
        ),
      }}
      over={page.data?.reading_day_passed ?? false}
      onMyWorkMissing={() => setAsking(!asking)}
    >
      {asking && page.data && step && (
        <MissingWork studentId={studentId} page={page.data} step={step} />
      )}
    </EvidencePanelView>
  );
}

function WhatWasSent({ page }: { page: CompetencyPage }) {
  const closing = closingStep(page.steps);
  return (
    <>
      {transferSteps(page.steps).map((step) => (
        <TransferSent key={step.id} page={page} step={step} />
      ))}
      {closing && (
        <section data-testid="home-plan" className="flex flex-col gap-2">
          <h3 className="font-semibold">Your Evidence Plan</h3>
          <PlanSent page={page} step={closing} />
        </section>
      )}
    </>
  );
}

export function OpenCompetency(props: Props) {
  const { competency, page } = props;
  return (
    <article className="flex min-w-0 flex-col gap-6 text-sm md:col-start-2 md:row-[1/span_calc(var(--competencies)+1)]">
      <div className="flex flex-col items-start gap-3">
        <h2 className="text-2xl font-semibold">
          {competency.id}: {competency.title}
        </h2>
        <Button asChild>
          <Link
            to="/competencies/$competency"
            params={{ competency: competency.id }}
          >
            Open the path, {competency.minutes} minutes
          </Link>
        </Button>
      </div>
      <EvidenceFound {...props} />
      {page.data && <WhatWasSent page={page.data} />}
      {page.isError && (
        <p role="alert">What you sent cannot be shown just now.</p>
      )}
    </article>
  );
}
