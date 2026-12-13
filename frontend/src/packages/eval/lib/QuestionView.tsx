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

function numbered(question: QuestionOut) {
  if (question.asked === "follow-up")
    return `Follow-up of question ${question.number} of ${question.total}`;
  if (question.asked === "changed-constraint") return "Changed constraint";
  return `Question ${question.number} of ${question.total}`;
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
        <p data-testid="eval-question-number">{numbered(question)}</p>
        <p data-testid="eval-clock">
          {minutesAndSeconds(spent)} spent on {question.competency}, of{" "}
          {question.budget_minutes} minutes
        </p>
      </div>
      {question.asked === "changed-constraint" && (
        <p className="text-sm">
          This question is optional, and taking it never counts against you.
        </p>
      )}
      <p className="whitespace-pre-line text-lg">{question.wording}</p>
      {question.link && (
        <p className="text-sm text-muted-foreground">
          About the link you gave:{" "}
          <a
            href={question.link}
            target="_blank"
            rel="noreferrer"
            data-testid="eval-follow-up-link"
            className="break-all underline"
          >
            {question.link}
          </a>
        </p>
      )}
    </section>
  );
}
