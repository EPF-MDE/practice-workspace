import { useQuery } from "@tanstack/react-query";
import {
  type AnsweredQuestionOut,
  type FollowUpOut,
  InstructorService,
  type PointOut,
  type StudentDetailOut,
} from "@/client";
import { Button } from "@/components/ui/button";
import { AnswerAndProposal } from "./AnswerAndProposal";
import { AtTheDesk } from "./AtTheDesk";
import { DeskNotes } from "./DeskNotes";
import { ErrorAlert } from "./ErrorAlert";
import { REFRESH_EVERY_MS, studentDetailKey } from "./instructorKeys";
import { proposed } from "./proposed";

export function StudentDetail({
  group,
  githubId,
  onClose,
}: {
  group: string;
  githubId: number;
  onClose: () => void;
}) {
  const detail = useQuery({
    queryKey: studentDetailKey(group, githubId),
    queryFn: async () =>
      (
        await InstructorService.studentDetail({
          path: { group, github_id: githubId },
        })
      ).data,
    refetchInterval: REFRESH_EVERY_MS,
  });
  const shown = detail.data;
  return (
    <section
      className="mt-4 flex flex-col gap-4 rounded-md border p-4"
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
              />
            ))}
          </ol>
        </>
      )}
    </section>
  );
}

function AnsweredQuestion({
  group,
  githubId,
  answered,
}: {
  group: string;
  githubId: number;
  answered: AnsweredQuestionOut;
}) {
  const { point, follow_up: followUp } = answered;
  const where = { group, githubId, question: point.question };
  return (
    <li
      className="flex flex-col gap-3 border-t pt-4"
      data-testid="detail-answer"
      data-question={point.question}
    >
      <h3 className="font-medium">
        Question {point.question}, {point.competency}
        {point.point && ` (${point.point})`}: {proposed(point)}
      </h3>
      <p>{answered.wording}</p>
      <Expectations expectation={answered.expectation} />
      <AnswerAndProposal
        answer={answered.answer}
        type={point.type}
        followUpLink={followUp?.link}
      />
      {answered.to_ask_at_the_desk && (
        <p className="text-sm" data-testid="detail-to-ask">
          <span className="font-medium">To ask at the desk: </span>
          {answered.to_ask_at_the_desk}
        </p>
      )}
      <DeskNotes
        {...where}
        followUp={false}
        notes={answered.answer.desk_notes}
        toAsk={answered.to_ask_at_the_desk ?? ""}
      />
      {followUp && (
        <FollowUpShown {...where} followUp={followUp} type={point.type} />
      )}
    </li>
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
    <header className="flex flex-wrap items-start gap-4">
      <div className="flex-1">
        <h2 className="text-lg font-semibold">{detail.name}</h2>
        <p className="text-sm" data-testid="detail-summary">
          {detail.summary ?? "No summary yet: no proposal has arrived."}
        </p>
      </div>
      <AtTheDesk
        group={group}
        githubId={detail.github_id}
        atTheDesk={detail.at_the_desk}
      />
      <Button size="sm" variant="ghost" onClick={onClose}>
        Close
      </Button>
    </header>
  );
}

function Expectations({
  expectation,
}: {
  expectation: AnsweredQuestionOut["expectation"];
}) {
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
      {expectation.map((expected) => (
        <div key={expected.level} className="contents">
          <dt className="font-medium">{expected.level}</dt>
          <dd>{expected.expectation}</dd>
        </div>
      ))}
    </dl>
  );
}

function FollowUpShown({
  followUp,
  type,
  ...where
}: {
  group: string;
  githubId: number;
  question: number;
  followUp: FollowUpOut;
  type: PointOut["type"];
}) {
  return (
    <div className="flex flex-col gap-3 border-l-4 pl-4">
      <p className="text-sm">
        <span className="font-medium">Follow-up shown: </span>
        {followUp.wording} ({followUp.link})
      </p>
      {followUp.answer ? (
        <>
          <AnswerAndProposal
            answer={followUp.answer}
            type={type}
            followUpLink={followUp.link}
          />
          <DeskNotes
            {...where}
            followUp
            notes={followUp.answer.desk_notes}
            toAsk=""
          />
        </>
      ) : (
        <p className="text-sm italic">Not answered yet.</p>
      )}
    </div>
  );
}
