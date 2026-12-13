import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { EvalService, type EvalScreenOut } from "@/client";
import { errorMessage } from "@/packages/shared/errorMessage";
import { AnswerForm } from "./AnswerForm";
import { QuestionView } from "./QuestionView";
import { BreakNext, EndScreen, NoQuestionSet } from "./Screens";

const QUESTION_KEY = ["eval", "question"];

export function OpenEval() {
  const queryClient = useQueryClient();
  const [saved, setSaved] = useState(false);
  const current = useQuery({
    queryKey: QUESTION_KEY,
    queryFn: async () => (await EvalService.currentQuestion()).data,
  });
  const onSaved = (next: EvalScreenOut) => {
    queryClient.setQueryData(QUESTION_KEY, next);
    setSaved(true);
  };
  if (current.error) return <p role="alert">{errorMessage(current.error)}</p>;
  const shown = current.data;
  if (!shown) return null;
  return (
    <>
      {saved && (
        <output className="text-sm text-muted-foreground">Answer saved.</output>
      )}
      <Shown shown={shown} shownAt={current.dataUpdatedAt} onSaved={onSaved} />
    </>
  );
}

function Shown({
  shown,
  shownAt,
  onSaved,
}: {
  shown: EvalScreenOut;
  shownAt: number;
  onSaved: (next: EvalScreenOut) => void;
}) {
  if (shown.screen === "end") return <EndScreen />;
  if (shown.screen === "break-next") return <BreakNext />;
  if (shown.screen === "no-question-set" || !shown.question)
    return <NoQuestionSet />;
  const question = shown.question;
  return (
    <div
      className="flex flex-col gap-6"
      data-testid="eval-question"
      data-number={question.number}
    >
      <QuestionView question={question} shownAt={shownAt} />
      <AnswerForm
        key={question.number}
        number={question.number}
        onSaved={onSaved}
      />
    </div>
  );
}
