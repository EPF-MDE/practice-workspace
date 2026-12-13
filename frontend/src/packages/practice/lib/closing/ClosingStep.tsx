import { useSuspenseQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import type { CompetencyPage, StepOut } from "@/client";
import { courseQuery } from "@/course";
import { EvidenceProject } from "@/packages/evidence/EvidenceProject";
import {
  EvidencePanelView,
  openQuestion,
  useReadingOfEachPoint,
} from "@/packages/evidence/EvidencePanel";
import { type DraftScope } from "@/packages/shared/drafts";
import { pointBlocks } from "../progress";
import { ExampleField, PlanEditor, PlanSendBar } from "./EvidencePlanForm";
import { type Point, SelfAssessmentForm } from "./SelfAssessmentForm";
import {
  useEvidence,
  useExample,
  usePlan,
  useSendPlan,
} from "./useEvidencePlan";
import { hints, useLevels, useSendLevels } from "./useSelfAssessment";

type Props = DraftScope & {
  step: StepOut;
  page: CompetencyPage;
  intro: ReactNode;
  question: ReactNode;
};

function useClosing({
  page,
  points,
  ...scope
}: DraftScope & { page: CompetencyPage; points: Point[] }) {
  const { data: course } = useSuspenseQuery(courseQuery);
  const reading = useReadingOfEachPoint(scope.competency, points);
  const levels = useLevels(scope, page, {
    course,
    foundLinks: reading.foundLinks,
  });
  const sendLevels = useSendLevels(scope, page, levels.rated);
  const plan = usePlan(scope, page, levels);
  const example = useExample(scope, plan.stored);
  const evidence = useEvidence(scope);
  const sending = useSendPlan({
    scope,
    plan,
    example: example.example,
    evidence,
    confirmation: page.confirmation,
  });
  return { reading, levels, sendLevels, plan, example, evidence, sending };
}

export function ClosingStep({ intro, question, ...props }: Props) {
  const { competency, step } = props;
  return (
    <>
      <div data-testid="closing-intro" className="flex min-w-0 flex-col gap-4">
        {intro}
      </div>
      <div className="min-w-0 self-start">
        <EvidencePanelView
          competency={competency}
          points={pointBlocks(step)}
          shows={{ by: "point" }}
          over={props.page.reading_day_passed}
          onMyWorkMissing={() => openQuestion(step.id)}
        />
      </div>
      <div className="col-span-full flex min-w-0 flex-col gap-6">
        <ClosingForms {...props} />
        {question}
      </div>
    </>
  );
}

function ClosingForms({
  studentId,
  competency,
  step,
  page,
}: Omit<Props, "intro" | "question">) {
  const points = pointBlocks(step);
  const { reading, levels, sendLevels, plan, example, evidence, sending } =
    useClosing({ studentId, competency, page, points });
  const over = page.reading_day_passed;

  return (
    <>
      <SelfAssessmentForm
        points={points}
        page={page}
        levels={levels}
        hints={hints(studentId, page)}
        sendLevels={sendLevels}
        readingOf={reading.readingOf}
      />
      <PlanEditor plan={plan} over={over} />
      <EvidenceProject
        competency={competency}
        draft={evidence.evidence}
        onDraft={evidence.draftEvidence}
        ridesWithClose={!plan.stored?.confirmed}
        over={over}
      >
        <ExampleField example={example} over={over} />
        <PlanSendBar
          plan={plan}
          example={example.example}
          over={over}
          sending={sending}
        />
      </EvidenceProject>
      {over && (
        <output className="block rounded-md border p-3 text-sm">
          The Reading Day has passed: your Self-assessment and Evidence Plan no
          longer change.
        </output>
      )}
    </>
  );
}
