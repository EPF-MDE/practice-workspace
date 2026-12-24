import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { EvalService, type EvalScreenOut, type QuestionOut } from "@/client";
import { errorMessage } from "@/packages/shared/errorMessage";
import { AnswerForm } from "./AnswerForm";
import { questionKey } from "./asked";
import { useCopyToast } from "./clipboard";
import { interruption } from "./DefocusPanel";
import { Ending } from "./Ending";
import { QuestionView } from "./QuestionView";
import { Rules } from "./Rules";
import { SampleQuestion } from "./SampleQuestion";
import { BreakOffered } from "./SoloSession";
import { BreakNext, NoQuestionSet } from "./Screens";
import { useDefocus } from "./useDefocus";

const QUESTION_KEY = ["eval", "question"];

function useShownScreen() {
  const queryClient = useQueryClient();
  const [sent, setSent] = useState(false);
  const current = useQuery({
    queryKey: QUESTION_KEY,
    queryFn: async () => (await EvalService.currentQuestion()).data,
  });
  const show = (next: EvalScreenOut, afterAnAnswer: boolean) => {
    queryClient.setQueryData(QUESTION_KEY, next);
    setSent(afterAnAnswer);
  };
  return {
    current,
    sent,
    onSent: (next: EvalScreenOut) => show(next, true),
    onPassedScreen: (next: EvalScreenOut) => show(next, false),
  };
}

export function OpenEval({
  studentId,
  solo,
}: {
  studentId: number;
  solo: boolean;
}) {
  const { current, sent, onSent, onPassedScreen } = useShownScreen();
  const shownQuestion =
    current.data?.screen === "question" && current.data.question
      ? questionKey(current.data.question)
      : null;
  const watched = useDefocus(shownQuestion);
  if (current.error) return <p role="alert">{errorMessage(current.error)}</p>;
  const shown = current.data;
  if (!shown) return null;
  const interrupted = interruption(
    watched,
    `${shownQuestion}-${watched.defocus.seconds_away}`
  );
  if (interrupted) return interrupted;
  if (shown.screen === "end")
    return (
      <Ending
        studentId={studentId}
        over="That was your last question."
        solo={solo}
      />
    );
  return (
    <>
      <output className="min-h-5 text-sm text-muted-foreground">
        {sent && "Answer saved."}
      </output>
      <Shown
        shown={shown}
        shownAt={current.dataUpdatedAt}
        onSent={onSent}
        onPassedScreen={onPassedScreen}
        studentId={studentId}
      />
    </>
  );
}

function Shown({
  shown,
  shownAt,
  onSent,
  onPassedScreen,
  studentId,
}: {
  shown: EvalScreenOut;
  shownAt: number;
  onSent: (next: EvalScreenOut) => void;
  onPassedScreen: (next: EvalScreenOut) => void;
  studentId: number;
}) {
  if (shown.screen === "rules")
    return <Rules rules={shown.rules ?? ""} onPassed={onPassedScreen} />;
  if (shown.screen === "sample")
    return <SampleQuestion onPassed={onPassedScreen} />;
  if (shown.screen === "break-next") return <BreakNext />;
  if (shown.screen === "break-offered")
    return <BreakOffered onPassed={onPassedScreen} />;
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
        callsForALink={question.calls_for_a_link}
        onSent={onSent}
      />
      {toast}
    </div>
  );
}
