import type { AnswerOut } from "@/client";

export function AnswerText({ answer }: { answer: AnswerOut }) {
  return (
    <div
      className="flex flex-col gap-1 text-sm"
      data-testid="detail-answer-text"
    >
      <p className="font-medium">
        {answer.follow_up ? "Answer to the follow-up" : "Answer"}
      </p>
      {answer.dont_know ? (
        <p className="italic">I don't know</p>
      ) : (
        <p className="whitespace-pre-wrap">{answer.text}</p>
      )}
      {answer.link && (
        <a className="break-all underline" href={answer.link}>
          {answer.link}
        </a>
      )}
    </div>
  );
}
