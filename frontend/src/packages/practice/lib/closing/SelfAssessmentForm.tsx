import type { ReactNode } from "react";
import type { CheckPointOut, CompetencyPage, PointBlock } from "@/client";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { READ_LEFT_LOOK_UP_RIGHT } from "@/packages/shared/columns";
import { Html } from "@/packages/shared/Html";
import { errorMessage } from "@/packages/shared/errorMessage";
import type { Levels, useSendLevels } from "./useSelfAssessment";

export type Point = PointBlock & { type: "point" };

type PointProps = {
  point: Point;
  levels: Levels;
  closed: boolean;
  over: boolean;
};

function LevelChoices({ point, levels, closed, over }: PointProps) {
  const mine = levels.levels[point.id];
  const before = levels.sent[point.id]?.level;
  return (
    <div
      className="flex flex-wrap gap-4"
      role="radiogroup"
      aria-label={`Your level on ${point.id}`}
    >
      {levels.scale.map((level) => (
        <label key={level.id} className="flex items-center gap-1">
          <input
            type="radio"
            name={`level-${point.id}`}
            value={level.id}
            checked={mine?.level === level.id}
            disabled={
              over ||
              (closed &&
                before !== undefined &&
                level.id !== levels.topLevel.id &&
                level.id !== before)
            }
            onChange={() => levels.rate(point.id, { level: level.id })}
          />
          {level.label}
        </label>
      ))}
    </div>
  );
}

function DoneLink({
  point,
  link,
  over,
  rate,
}: {
  point: Point;
  link: string;
  over: boolean;
  rate: Levels["rate"];
}) {
  return (
    <div className="flex flex-col gap-1 rounded-md bg-muted p-3 text-sm">
      {point.proof_html && (
        <div>
          <span className="font-semibold">The proof: </span>
          <Html html={point.proof_html} className="inline" />
        </div>
      )}
      <label className="flex flex-col gap-1">
        The link to it, on GitHub or GitLab
        <input
          name={`link-${point.id}`}
          className="rounded-md border bg-background p-2"
          placeholder="https://github.com/…"
          value={link}
          disabled={over}
          onChange={(event) => rate(point.id, { link: event.target.value })}
        />
      </label>
    </div>
  );
}

function PointHints({
  point,
  checks,
}: {
  point: Point;
  checks: CheckPointOut[];
}) {
  return (
    <div
      className="text-sm text-muted-foreground"
      data-testid={`hints-${point.id}`}
    >
      A hint, from the check points you ticked as missed:
      <ul className="list-disc pl-5">
        {checks.map((check) => (
          <li key={check.id}>
            <Html html={check.html} />
          </li>
        ))}
      </ul>
    </div>
  );
}

function PointFieldset(props: PointProps & { checks: CheckPointOut[] }) {
  const { point, levels, over, checks } = props;
  const mine = levels.levels[point.id];
  return (
    <fieldset
      data-testid={`point-${point.id}`}
      className="flex flex-col gap-2 rounded-lg border p-4"
    >
      <legend className="px-1 font-semibold">
        {point.id}{" "}
        <span className="font-normal text-muted-foreground">
          ({point.band})
        </span>
      </legend>
      <Html html={point.statement_html} />
      <LevelChoices {...props} />
      {mine?.level === levels.topLevel.id && (
        <DoneLink
          point={point}
          link={mine.link}
          over={over}
          rate={levels.rate}
        />
      )}
      {checks.length > 0 && <PointHints point={point} checks={checks} />}
    </fieldset>
  );
}

function LevelsSendBar({
  page,
  levels: { changed, missingLink, topLevel },
  over,
  sendLevels,
}: {
  page: CompetencyPage;
  levels: Levels;
  over: boolean;
  sendLevels: ReturnType<typeof useSendLevels>;
}) {
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Button
        disabled={
          over || sendLevels.isPending || !changed || Boolean(missingLink)
        }
        onClick={() => sendLevels.mutate()}
      >
        {page.self_assessment
          ? "Send my new Self-assessment"
          : "Send my Self-assessment"}
      </Button>
      {missingLink && (
        <span className="text-sm text-destructive">
          {missingLink[0]}: "{topLevel.label}" needs a link to your work on
          GitHub or GitLab.
        </span>
      )}
      {page.self_assessment && (
        <span className="text-sm text-muted-foreground" data-testid="sa-sent">
          Version {page.self_assessment.version} sent{" "}
          {new Date(page.self_assessment.sent_at).toLocaleString()}.
        </span>
      )}
      {sendLevels.isError && (
        <span role="alert" className="text-sm text-destructive">
          {errorMessage(sendLevels.error)}
        </span>
      )}
    </div>
  );
}

function SelfAssessmentHead({
  page,
  levels,
  reading,
}: {
  page: CompetencyPage;
  levels: Levels;
  reading: ReactNode;
}) {
  return (
    <div className={cn("grid items-start gap-4", READ_LEFT_LOOK_UP_RIGHT)}>
      <div className="flex flex-col gap-2">
        <h3 className="text-xl font-semibold">Your Self-assessment</h3>
        {page.closed && !page.reading_day_passed && (
          <output className="block rounded-md border p-3 text-sm">
            The workspace has closed. Until the Reading Day, a point you have
            not rated yet can still take its first level, any of them. A point
            you have rated can only move up to "{levels.topLevel.label}", with a
            link.
          </output>
        )}
      </div>
      {reading}
    </div>
  );
}

function PointRow({
  reading,
  children,
}: {
  reading: ReactNode;
  children: ReactNode;
}) {
  return (
    <li
      className={cn(
        "grid items-start gap-3",
        reading && READ_LEFT_LOOK_UP_RIGHT
      )}
    >
      {children}
      {reading}
    </li>
  );
}

export function SelfAssessmentForm({
  points,
  page,
  levels,
  hints,
  sendLevels,
  reading,
  readingOf,
}: {
  points: Point[];
  page: CompetencyPage;
  levels: Levels;
  hints: Record<string, CheckPointOut[]>;
  sendLevels: ReturnType<typeof useSendLevels>;
  reading: ReactNode;
  readingOf: (point: string) => ReactNode;
}) {
  const over = page.reading_day_passed;
  return (
    <>
      <SelfAssessmentHead page={page} levels={levels} reading={reading} />
      <ol
        aria-label="Your Self-assessment and the Repository reading, point by point"
        className="flex flex-col gap-4"
      >
        {points.map((point) => (
          <PointRow key={point.id} reading={readingOf(point.id)}>
            <PointFieldset
              point={point}
              levels={levels}
              closed={page.closed}
              over={over}
              checks={hints[point.id] ?? []}
            />
          </PointRow>
        ))}
      </ol>
      <LevelsSendBar
        page={page}
        levels={levels}
        over={over}
        sendLevels={sendLevels}
      />
    </>
  );
}
