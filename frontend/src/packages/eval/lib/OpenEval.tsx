import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { EvalService, type EvalScreenOut, type QuestionOut } from "@/client";
import { errorMessage } from "@/packages/shared/errorMessage";
import { AnswerForm } from "./AnswerForm";
import { questionKey } from "./asked";
import { useCopyToast } from "./clipboard";
import { DefocusSoFar, interruption } from "./DefocusPanel";
import { QuestionView } from "./QuestionView";
import { Rules } from "./Rules";
import { SampleQuestion } from "./SampleQuestion";
import { ChangedConstraintOrFinish } from "./ChangedConstraintOrFinish";
import { BreakNext, EndScreen, NoQuestionSet } from "./Screens";
import { useDefocus } from "./useDefocus";

const QUESTION_KEY = ["eval", "question"];

export function OpenEval({ studentId }: { studentId: number }) {
  const queryClient = useQueryClient();
  const [sent, setSent] = useState(false);
  const current = useQuery({
    queryKey: QUESTION_KEY,
    queryFn: async () => (await EvalService.currentQuestion()).data,
  });
  const onChosen = (next: EvalScreenOut) => {
    queryClient.setQueryData(QUESTION_KEY, next);
    setSent(false);
  };
  const shownQuestion =
    current.data?.screen === "question" && current.data.question
      ? questionKey(current.data.question)
      : null;
  const watched = useDefocus(shownQuestion);
  const onSent = (next: EvalScreenOut) => {
    queryClient.setQueryData(QUESTION_KEY, next);
    setSent(true);
  };
  if (current.error) return <p role="alert">{errorMessage(current.error)}</p>;
  const shown = current.data;
  if (!shown) return null;
  const interrupted = interruption(
    watched,
    `${shownQuestion}-${watched.defocus.seconds_away}`
  );
  if (interrupted) return interrupted;
  return (
    <>
      {sent && (
        <output className="text-sm text-muted-foreground">Answer saved.</output>
      )}
      <Shown
        shown={shown}
        shownAt={current.dataUpdatedAt}
        onSent={onSent}
        onChosen={onChosen}
        studentId={studentId}
      />
      <DefocusSoFar seconds={watched.defocus.seconds_away} />
    </>
  );
}

function Shown({
  shown,
  shownAt,
  onSent,
  onChosen,
  studentId,
}: {
  shown: EvalScreenOut;
  shownAt: number;
  onSent: (next: EvalScreenOut) => void;
  onChosen: (next: EvalScreenOut) => void;
  studentId: number;
}) {
  if (shown.screen === "rules")
    return <Rules rules={shown.rules ?? ""} onPassed={onChosen} />;
  if (shown.screen === "sample") return <SampleQuestion onPassed={onChosen} />;
  if (shown.screen === "end") return <EndScreen />;
  if (shown.screen === "changed-constraint-or-finish")
    return <ChangedConstraintOrFinish onChosen={onChosen} />;
  if (shown.screen === "break-next") return <BreakNext />;
  if (shown.screen === "no-question-set" || !shown.question)
    return <NoQuestionSet />;
  return (
    <Question
      question={shown.question}
      shownAt={shownAt}
      onSent={onSent}
      studentId={studentId}
    />
  );
}

function Question({
  question,
  shownAt,
  onSent,
  studentId,
}: {
  question: QuestionOut;
  shownAt: number;
  onSent: (next: EvalScreenOut) => void;
  studentId: number;
}) {
  const { onCopy, toast } = useCopyToast();
  return (
    <div
      className="flex flex-col gap-6"
      data-testid="eval-question"
      data-number={question.number}
      data-asked={question.asked}
      onCopy={onCopy}
      onCut={onCopy}
    >
      <QuestionView question={question} shownAt={shownAt} />
      <AnswerForm
        key={questionKey(question)}
        question={{
          studentId,
          version: question.question_set_version,
          number: question.number,
          asked: question.asked,
          kept: question.draft,
        }}
        onSent={onSent}
      />
      {toast}
    </div>
  );
}
