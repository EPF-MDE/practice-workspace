import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import {
  type AnsweredQuestionOut,
  InstructorService,
  type StudentDetailOut,
} from "@/client";
import { Button } from "@/components/ui/button";
import { AnswerText } from "./AnswerText";
import { AtTheDesk } from "./AtTheDesk";
import { CriterionSides } from "./CriterionSides";
import { DeskNotes } from "./DeskNotes";
import { ErrorAlert } from "./ErrorAlert";
import { REFRESH_EVERY_MS, studentDetailKey } from "./instructorKeys";
import { OnDemand } from "./OnDemand";

function useStudentDetail(group: string, githubId: number) {
  return useQuery({
    queryKey: studentDetailKey(group, githubId),
    queryFn: async () =>
      (
        await InstructorService.studentDetail({
          path: { group, github_id: githubId },
        })
      ).data,
    refetchInterval: REFRESH_EVERY_MS,
  });
}

export function StudentDetail({
  group,
  githubId,
  question,
  onClose,
}: {
  group: string;
  githubId: number;
  question?: number;
  onClose: () => void;
}) {
  const detail = useStudentDetail(group, githubId);
  const shown = detail.data;
  const section = useScrolledTo(question, shown !== undefined);
  return (
    <section
      ref={section}
      className="flex flex-col gap-4 rounded-md border px-4 pt-2 pb-4"
      aria-label={shown ? `${shown.name}'s detail` : "Student's detail"}
      data-testid="student-detail"
    >
      <ErrorAlert error={detail.error} />
      {shown && (
        <>
          <DetailHeader group={group} detail={shown} onClose={onClose} />
          {shown.answers?.length === 0 && (
            <p className="text-sm text-muted-foreground">No answer yet.</p>
          )}
          <ol className="flex flex-col gap-6">
            {shown.answers?.map((answered) => (
              <AnsweredQuestion
                key={answered.point.question}
                group={group}
                githubId={githubId}
                answered={answered}
                calledFor={answered.point.question === question}
              />
            ))}
          </ol>
        </>
      )}
    </section>
  );
}

function useScrolledTo(question: number | undefined, isLoaded: boolean) {
  const section = useRef<HTMLElement>(null);
  useEffect(() => {
    if (!isLoaded) return;
    const answer = section.current?.querySelector(
      `[data-question="${question}"]`
    );
    (answer ?? section.current)?.scrollIntoView();
  }, [question, isLoaded]);
  return section;
}

type AnsweredProps = {
  group: string;
  githubId: number;
  answered: AnsweredQuestionOut;
  calledFor: boolean;
};

function AnsweredQuestion({ answered, ...desk }: AnsweredProps) {
  const { point, answer, follow_up: followUp } = answered;
  return (
    <li
      className="flex scroll-mt-16 flex-col gap-3 border-t pt-4"
      data-testid="detail-answer"
      data-question={point.question}
    >
      <h3 className="font-medium">
        Question {point.question}, {point.competency} ({point.point})
      </h3>
      <div className="grid gap-6 lg:grid-cols-[1fr_18rem]">
        <div className="flex min-w-0 flex-col gap-3">
          <AnswerText answer={answer} />
          {followUp?.answer && <AnswerText answer={followUp.answer} />}
          <CriterionSides
            answered={answered}
            withLink={Boolean(answer.link ?? followUp?.link)}
          />
          <OnDemand answered={answered} />
        </div>
        <ToSettle answered={answered} {...desk} />
      </div>
    </li>
  );
}

function ToSettle({ answered, calledFor, ...student }: AnsweredProps) {
  const { answer, follow_up: followUp, to_ask_at_the_desk: toAsk } = answered;
  const afterIt = followUp?.answer;
  return (
    <div className="flex flex-col gap-3">
      {toAsk && (
        <p className="whitespace-pre-line text-sm" data-testid="detail-to-ask">
          <span className="font-medium">To ask at the desk: </span>
          {toAsk}
        </p>
      )}
      <DeskNotes
        {...student}
        question={answered.point.question}
        followUp={Boolean(afterIt)}
        notes={[...answer.desk_notes, ...(afterIt?.desk_notes ?? [])]}
        toAsk={toAsk ?? ""}
        formOpen={calledFor}
      />
    </div>
  );
}

function DetailHeader({
  group,
  detail,
  onClose,
}: {
  group: string;
  detail: StudentDetailOut;
  onClose: () => void;
}) {
  return (
    <>
      <header className="sticky top-0 z-10 flex flex-wrap items-center gap-4 bg-background py-2">
        <h2 className="flex-1 text-lg font-semibold">{detail.name}</h2>
        <AtTheDesk
          group={group}
          githubId={detail.github_id}
          atTheDesk={detail.at_the_desk}
        />
        <Button size="sm" variant="ghost" onClick={onClose}>
          Close
        </Button>
      </header>
      <p className="text-sm" data-testid="detail-summary">
        {detail.summary
          ? `AI's summary: ${detail.summary}`
          : "No summary yet: no proposal has arrived."}
      </p>
    </>
  );
}
