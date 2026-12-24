import { useEffect, useState } from "react";
import type { QuestionOut } from "@/client";
import { isFollowUp } from "./asked";

const SECOND = 1_000;
const MINUTE = 60 * SECOND;

function useMinutesSpent(secondsSpent: number, shownAt: number) {
  const [now, setNow] = useState(() => Date.now());
  const spent = secondsSpent * SECOND + Math.max(0, now - shownAt);
  useEffect(() => {
    const nextMinute = setTimeout(
      () => setNow(Date.now()),
      MINUTE - (spent % MINUTE)
    );
    return () => clearTimeout(nextMinute);
  }, [spent]);
  return Math.floor(spent / MINUTE);
}

function placeOf({ asked, competency, number, total }: QuestionOut) {
  const followUp = isFollowUp(asked) ? "follow-up of " : "";
  return `${competency}, ${followUp}question ${number} of ${total}`;
}

export function QuestionView({
  question,
  shownAt,
}: {
  question: QuestionOut;
  shownAt: number;
}) {
  const minutes = useMinutesSpent(question.seconds_spent, shownAt);
  return (
    <section aria-label="Question" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 text-sm text-muted-foreground">
        <h2 data-testid="eval-question-number">{placeOf(question)}</h2>
        <p data-testid="eval-time">
          {minutes} min on {question.competency}. {question.budget_minutes} min
          is a guide, not a limit.
        </p>
      </div>
      <p className="whitespace-pre-line text-xl leading-relaxed wrap-anywhere">
        {question.wording}
      </p>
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
