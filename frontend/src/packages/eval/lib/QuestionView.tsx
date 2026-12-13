import { useEffect, useState } from "react";
import type { QuestionOut } from "@/client";

const SECOND = 1_000;

function minutesAndSeconds(seconds: number) {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

function useSecondsSince(seconds: number, since: number) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), SECOND);
    return () => clearInterval(timer);
  }, []);
  return seconds + Math.max(0, Math.floor((now - since) / SECOND));
}

export function QuestionView({
  question,
  shownAt,
}: {
  question: QuestionOut;
  shownAt: number;
}) {
  const spent = useSecondsSince(question.seconds_spent, shownAt);
  return (
    <section aria-label="Question" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2 text-sm text-muted-foreground">
        <p>
          {question.competency}, {question.competency_title}
        </p>
        <p data-testid="eval-question-number">
          Question {question.number} of {question.total}
        </p>
        <p data-testid="eval-clock">
          {minutesAndSeconds(spent)} spent on {question.competency}, of{" "}
          {question.budget_minutes} minutes
        </p>
      </div>
      <p className="whitespace-pre-line text-lg">{question.wording}</p>
    </section>
  );
}
