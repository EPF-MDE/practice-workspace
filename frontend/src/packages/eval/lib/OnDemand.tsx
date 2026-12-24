import type {
  AnsweredQuestionOut,
  AnswerOut,
  CriterionOut,
  FollowUpOut,
} from "@/client";
import { minutesAndSeconds } from "./minutesAndSeconds";
import { Proposal } from "./Proposal";

export function OnDemand({ answered }: { answered: AnsweredQuestionOut }) {
  const { answer, follow_up: followUp } = answered;
  const defocus = [...answer.defocus, ...(followUp?.answer?.defocus ?? [])];
  const held = [
    "The whole question",
    "the other levels",
    defocus.length > 0 && "the Defocus",
    followUp && "the follow-up",
  ].filter(Boolean);
  return (
    <details className="text-sm">
      <summary className="cursor-pointer">{held.join(", ")}</summary>
      <div className="flex flex-col gap-3 py-3 pl-4">
        <p className="whitespace-pre-line" data-testid="detail-question">
          {answered.wording}
        </p>
        <OtherLevels
          expectation={answered.expectation}
          criterion={answered.criterion}
        />
        {defocus.length > 0 && (
          <div data-testid="detail-defocus">
            <p className="font-medium">Defocus</p>
            <p className="whitespace-pre-line">
              {defocus.map(inWords).join("\n")}
            </p>
          </div>
        )}
        {followUp && <FollowUpShown answer={answer} followUp={followUp} />}
      </div>
    </details>
  );
}

function inWords(away: AnswerOut["defocus"][number]) {
  return `${minutesAndSeconds(away.seconds)}, ${away.reason || "no reason asked"}`;
}

function OtherLevels({
  expectation,
  criterion,
}: {
  expectation: AnsweredQuestionOut["expectation"];
  criterion: CriterionOut | null | undefined;
}) {
  const aimedAt = criterion?.level ?? criterion?.verdict;
  return (
    <dl
      className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1"
      data-testid="detail-other-levels"
    >
      {expectation
        .filter(({ level }) => level !== aimedAt)
        .map((expected) => (
          <div key={expected.level} className="contents">
            <dt className="font-medium">{expected.level}</dt>
            <dd>{expected.expectation}</dd>
          </div>
        ))}
    </dl>
  );
}

function FollowUpShown({
  answer,
  followUp,
}: {
  answer: AnswerOut;
  followUp: FollowUpOut;
}) {
  return (
    <div className="flex flex-col gap-2" data-testid="detail-follow-up">
      <p className="whitespace-pre-line">
        <span className="font-medium">Follow-up shown: </span>
        {followUp.wording} ({followUp.link})
      </p>
      {!followUp.answer && <p className="italic">Not answered yet.</p>}
      {followUp.answer?.proposal && answer.proposal && (
        <>
          <p>Before the follow-up:</p>
          <Proposal proposal={answer.proposal} withLink />
        </>
      )}
    </div>
  );
}
