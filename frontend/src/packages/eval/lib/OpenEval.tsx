import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { EvalService, type EvalScreenOut } from "@/client";
import { errorMessage } from "@/packages/shared/errorMessage";
import { AnswerForm, type Drafting } from "./AnswerForm";
import { DefocusPanel, DefocusSoFar } from "./DefocusPanel";
import { QuestionView } from "./QuestionView";
import { ChangedConstraintOrFinish } from "./ChangedConstraintOrFinish";
import { BreakNext, EndScreen, NoQuestionSet } from "./Screens";
import { useDefocus } from "./useDefocus";

const QUESTION_KEY = ["eval", "question"];

export function OpenEval({ drafting }: { drafting: Drafting }) {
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
      ? `${current.data.question.number}-${current.data.question.asked}`
      : null;
  const { defocus, explain } = useDefocus(shownQuestion);
  const onSent = (next: EvalScreenOut) => {
    queryClient.setQueryData(QUESTION_KEY, next);
    setSent(true);
  };
  if (current.error) return <p role="alert">{errorMessage(current.error)}</p>;
  const shown = current.data;
  if (!shown) return null;
  if (defocus.asks_why_seconds !== null)
    return (
      <DefocusPanel
        key={`${shownQuestion}-${defocus.seconds_away}`}
        seconds={defocus.asks_why_seconds}
        onExplain={explain}
      />
    );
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
        drafting={drafting}
      />
      <DefocusSoFar seconds={defocus.seconds_away} />
    </>
  );
}

function Shown({
  shown,
  shownAt,
  onSent,
  onChosen,
  drafting,
}: {
  shown: EvalScreenOut;
  shownAt: number;
  onSent: (next: EvalScreenOut) => void;
  onChosen: (next: EvalScreenOut) => void;
  drafting: Drafting;
}) {
  if (shown.screen === "end") return <EndScreen />;
  if (shown.screen === "changed-constraint-or-finish")
    return <ChangedConstraintOrFinish onChosen={onChosen} />;
  if (shown.screen === "break-next") return <BreakNext />;
  if (shown.screen === "no-question-set" || !shown.question)
    return <NoQuestionSet />;
  const question = shown.question;
  return (
    <div
      className="flex flex-col gap-6"
      data-testid="eval-question"
      data-number={question.number}
      data-asked={question.asked}
    >
      <QuestionView question={question} shownAt={shownAt} />
      <AnswerForm
        key={`${question.number}-${question.asked}`}
        number={question.number}
        asked={question.asked}
        drafting={drafting}
        onSent={onSent}
      />
    </div>
  );
}
