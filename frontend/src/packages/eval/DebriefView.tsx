import { useQuery } from "@tanstack/react-query";
import { AxiosError } from "axios";
import type {
  CompetencyLevelsOut,
  LevelCountOut,
  PointLevelsOut,
} from "@/client";
import { InstructorService } from "@/client";
import { errorMessage } from "@/packages/shared/errorMessage";
import { Html } from "@/packages/shared/Html";
import { REFRESH_EVERY_MS, debriefViewKey } from "./lib/instructorKeys";
import { NoEvalPage, Notice } from "./lib/Notice";
import { refusal } from "./lib/status";

const TITLE = "Debrief: the Group's levels per point";

function answers(count: number) {
  return count === 1 ? "1 answer" : `${count} answers`;
}

function students(count: number) {
  return count === 1 ? "1 Student" : `${count} Students`;
}

function notDueYet(error: unknown) {
  return error instanceof AxiosError && error.response?.status === 409;
}

export function DebriefView({ group }: { group: string }) {
  const view = useQuery({
    queryKey: debriefViewKey(group),
    queryFn: async () =>
      (await InstructorService.debriefView({ path: { group } })).data,
    refetchInterval: REFRESH_EVERY_MS,
    retry: false,
  });
  if (view.error && !view.data)
    return <Refused group={group} error={view.error} />;
  return (
    <main className="mx-auto flex max-w-[1800px] flex-col gap-8 p-10 text-2xl">
      <header className="flex flex-col gap-3">
        <h1 className="text-5xl font-semibold">
          {group}: the levels per point
        </h1>
        <p
          className="rounded-md border-2 border-dashed px-4 py-3 font-medium"
          data-testid="debrief-view-proposed"
        >
          Levels proposed by AI, not yet validated by the Instructor.
        </p>
      </header>
      {view.error && <p role="alert">{errorMessage(view.error)}</p>}
      {view.data?.competencies.map((competency) => (
        <CompetencyLevels
          key={competency.competency}
          competency={competency}
          fewest={view.data.fewest_students_shown}
        />
      ))}
    </main>
  );
}

function Refused({ group, error }: { group: string; error: unknown }) {
  const refused = refusal(error);
  if (refused === "no-eval") return <NoEvalPage />;
  if (refused === "signed-out")
    return (
      <Notice title={TITLE}>
        <a className="underline" href="/sign-in">
          Sign in with GitHub
        </a>
      </Notice>
    );
  if (refused === "not-the-instructor")
    return (
      <Notice title={TITLE}>
        <p>Only the Instructor opens the Debrief.</p>
      </Notice>
    );
  if (notDueYet(error))
    return (
      <Notice title={TITLE}>
        <p>
          The Debrief is not due yet for {group}: it opens in the session&apos;s
          last minutes, or once it is closed.
        </p>
      </Notice>
    );
  return (
    <Notice title={TITLE}>
      <p role="alert">{errorMessage(error)}</p>
    </Notice>
  );
}

function CompetencyLevels({
  competency,
  fewest,
}: {
  competency: CompetencyLevelsOut;
  fewest: number;
}) {
  const heading = `debrief-view-${competency.competency}`;
  return (
    <section aria-labelledby={heading} className="flex flex-col gap-6">
      <h2 id={heading} className="text-4xl font-semibold">
        {competency.competency}: {competency.title}
      </h2>
      <ol className="flex flex-col gap-6">
        {competency.points.map((point) => (
          <PointLevels key={point.point} point={point} fewest={fewest} />
        ))}
      </ol>
    </section>
  );
}

function PointLevels({
  point,
  fewest,
}: {
  point: PointLevelsOut;
  fewest: number;
}) {
  return (
    <li
      className="flex flex-col gap-3 rounded-md border-2 p-5"
      aria-label={point.point}
      data-testid="debrief-view-point"
    >
      <div className="flex gap-4">
        <span className="font-semibold">{point.point}</span>
        <Html html={point.statement_html} className="flex-1" />
      </div>
      <div className="flex flex-wrap items-start gap-x-10 gap-y-2">
        {point.levels ? (
          <Bars levels={point.levels} />
        ) : (
          <p className="flex-1 text-muted-foreground">
            Fewer than {fewest} Students with a level: levels not shown.
          </p>
        )}
        {point.pending > 0 && (
          <p
            className="text-muted-foreground"
            data-testid="debrief-view-pending"
          >
            {answers(point.pending)} still waiting for a proposal
          </p>
        )}
      </div>
    </li>
  );
}

function Bars({ levels }: { levels: LevelCountOut[] }) {
  const all = levels.reduce((sum, level) => sum + level.students, 0);
  return (
    <dl className="grid flex-1 grid-cols-[minmax(12rem,auto)_1fr] items-center gap-x-4 gap-y-2">
      {levels.map((level, index) => (
        <div key={level.level} className="contents">
          <dt className="font-medium">{level.label}</dt>
          <dd className="flex items-center gap-3">
            <span
              aria-hidden
              className="h-9 rounded-sm bg-foreground"
              style={{
                width: `${(level.students / all) * 80}%`,
                opacity: 0.35 + (0.65 * (index + 1)) / levels.length,
              }}
            />
            <span className="font-semibold tabular-nums">
              {students(level.students)}
            </span>
          </dd>
        </div>
      ))}
    </dl>
  );
}
