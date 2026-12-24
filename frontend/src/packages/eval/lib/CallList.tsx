import type { CallListOut, CallOut, CallReason } from "@/client";
import { Button } from "@/components/ui/button";
import { AtTheDesk } from "./AtTheDesk";
import { answers } from "./counts";
import { proposed } from "./proposed";

const WHY: Record<CallReason, (level: string, readingDay: string) => string> = {
  "no-question-set": () => "They have no question set, so they cannot start.",
  "strong-after-defocus": (level) =>
    `AI proposes “${level}” after a long Defocus.`,
  borderline: (level) => `AI proposes “${level}” and is not sure of it.`,
  "not-justified": (level) =>
    `AI proposes “${level}”: without a justification, the Band is Needs Work.`,
  "below-reading-day": (level, readingDay) =>
    `AI proposes “${level}”, below their Reading Day level, “${readingDay}”.`,
};

function why({ reason, point }: CallOut) {
  return WHY[reason](
    point ? proposed(point) : "",
    point?.reading_day_level ?? ""
  );
}

export type Opened = { githubId: number; question?: number };

export type Opening = {
  group: string;
  opened: Opened | null;
  onOpen: (opened: Opened | null) => void;
};

export function CallList({
  list,
  answersWaiting,
  ...opening
}: Opening & { list: CallListOut; answersWaiting: number }) {
  return (
    <section
      aria-label="Call list"
      className="flex flex-col gap-3 rounded-md border p-4"
    >
      {list.at_the_desk.length > 0 && (
        <div className="rounded-md bg-muted px-3">
          <h3 className="pt-3 font-medium">At the desk</h3>
          <ul aria-label="At the desk" className="divide-y">
            {list.at_the_desk.map((student) => (
              <StudentLine
                key={student.github_id}
                student={student}
                atTheDesk
                {...opening}
              />
            ))}
          </ul>
        </div>
      )}
      <h3 className="font-medium">Call list</h3>
      {list.to_call.length === 0 ? (
        <p className="text-sm" data-testid="nobody-to-call">
          {nobody(answersWaiting)}
        </p>
      ) : (
        <ol aria-label="Call list" className="divide-y">
          {list.to_call.map((student) => (
            <StudentLine
              key={student.github_id}
              student={student}
              atTheDesk={false}
              {...opening}
            />
          ))}
        </ol>
      )}
    </section>
  );
}

function nobody(answersWaiting: number) {
  return answersWaiting > 0
    ? `Nobody to call yet: ${answers(answersWaiting)} still waiting for a proposal.`
    : "Nobody to call: no answer is waiting for a proposal.";
}

type LineProps = Opening & {
  student: CallListOut["at_the_desk"][number];
  atTheDesk: boolean;
};

function StudentLine({ student, ...actions }: LineProps) {
  const { name, call } = student;
  return (
    <li
      aria-label={name}
      className="grid gap-x-4 gap-y-1 py-3 text-sm md:grid-cols-[12rem_1fr_auto]"
      data-reason={call?.reason}
    >
      <div>
        <p className="font-medium">{name}</p>
        {call?.point && (
          <p className="text-muted-foreground">
            Question {call.point.question}, {call.point.point}
          </p>
        )}
      </div>
      <div className="flex flex-col gap-1">
        {call && <p>{why(call)}</p>}
        {call?.to_ask_at_the_desk && (
          <p className="whitespace-pre-line" data-testid="call-to-ask">
            <span className="font-medium">To ask: </span>
            {call.to_ask_at_the_desk}
          </p>
        )}
      </div>
      <LineActions student={student} {...actions} />
    </li>
  );
}

function LineActions({ group, student, atTheDesk, opened, onOpen }: LineProps) {
  const { github_id: githubId, call } = student;
  const isOpened = opened?.githubId === githubId;
  const open = { githubId, question: call?.point?.question };
  return (
    <div className="flex items-start gap-2">
      <AtTheDesk group={group} githubId={githubId} atTheDesk={atTheDesk} />
      <Button
        size="sm"
        variant="outline"
        aria-expanded={isOpened}
        onClick={() => onOpen(isOpened ? null : open)}
      >
        Detail
      </Button>
    </div>
  );
}
