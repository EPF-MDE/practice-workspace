import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import type { CompetencyOut, CompetencyPage } from "@/client";
import { courseQuery } from "@/course";
import { Html } from "@/packages/shared/Html";
import {
  type DraftScope,
  lastPath,
  readSteps,
  startedAt,
} from "@/packages/shared/drafts";
import { pageQuery } from "./lib/pageQuery";
import { finishedSteps, greyedSteps, isKind } from "./lib/progress";
import { StepSection } from "./lib/StepSection";
import { TICK } from "./lib/time";
import { TopBar } from "./lib/TopBar";

function progressOf(page: CompetencyPage, read: string[]) {
  const { steps } = page;
  const finished = finishedSteps(steps, read);
  if (page.evidence_plan?.confirmed)
    for (const step of steps)
      if (isKind(step, "closing")) finished.add(step.id);
  const current = (
    steps.find((s) => !finished.has(s.id) && !s.optional) ?? steps.at(-1)
  )?.id;
  return { finished, greyed: greyedSteps(steps, finished), current };
}

function PathHeader({ page }: { page: CompetencyPage }) {
  return (
    <header className="mx-auto flex w-full max-w-[34rem] flex-col gap-2">
      <Link to="/" className="text-sm underline">
        Back to the home page
      </Link>
      <h1 className="text-3xl font-semibold">
        {page.competency}: {page.title}
      </h1>
      {page.closed && (
        <output className="block rounded-md border p-3">
          The workspace closed on {new Date(page.closes_at).toLocaleString()}.
          You can read everything, but no longer send answers or questions.
        </output>
      )}
      <Html html={page.intro_html} />
    </header>
  );
}

function useOpenedPath({ studentId, competency }: DraftScope) {
  const [started] = useState(() =>
    startedAt.get({ studentId, competency }, Date.now())
  );
  useEffect(() => {
    const scope = { studentId, competency };
    lastPath.set(scope);
    startedAt.set(scope, started);
    const stillOpen = () => startedAt.stillOpen(scope, Date.now());
    stillOpen();
    const timer = setInterval(stillOpen, TICK);
    return () => clearInterval(timer);
  }, [studentId, competency, started]);
  return started;
}

function PathView({
  scope,
  page,
  competencies,
}: {
  scope: DraftScope;
  page: CompetencyPage;
  competencies: CompetencyOut[];
}) {
  const [read, setRead] = useState(() => readSteps.get(scope));
  const started = useOpenedPath(scope);
  const { finished, greyed, current } = progressOf(page, read);
  return (
    <div>
      <TopBar
        competency={scope.competency}
        competencies={competencies}
        steps={page.steps}
        finished={finished}
        greyed={greyed}
        startedAt={started}
        currentStep={current}
      />
      <main className="isolate mx-auto flex max-w-[96rem] flex-col gap-8 p-6">
        <PathHeader page={page} />
        {page.steps.map((step) => (
          <StepSection
            key={step.id}
            {...scope}
            step={step}
            page={page}
            closed={page.closed}
            finished={finished.has(step.id)}
            greyed={greyed.has(step.id)}
            licenseKey={page.tldraw_license_key}
            onRead={() => setRead(readSteps.get(scope))}
          />
        ))}
      </main>
    </div>
  );
}

export function Path({
  studentId,
  competency,
}: {
  studentId: number;
  competency: string;
}) {
  const course = useQuery(courseQuery);
  const page = useQuery(pageQuery(competency));

  if (page.isPending || course.isPending)
    return <main className="p-8">Loading {competency}…</main>;
  if (page.isError || !page.data || course.isError || !course.data)
    return (
      <main className="p-8">
        This Competency cannot be shown.{" "}
        <Link to="/">Back to the home page</Link>
      </main>
    );
  return (
    <PathView
      key={competency}
      scope={{ studentId, competency }}
      page={page.data}
      competencies={course.data.competencies}
    />
  );
}
