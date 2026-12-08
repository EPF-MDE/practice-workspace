import { Check } from "lucide-react";
import { useEffect, useState } from "react";
import type { CompetencyOut, StepOut } from "@/client";
import { cn } from "@/lib/utils";
import {
  EvidencePanelView,
  openQuestion,
} from "@/packages/evidence/EvidencePanel";

function clock(minutes: number) {
  return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")}`;
}

function useMinutesSince(start: number) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 15_000);
    return () => clearInterval(timer);
  }, []);
  return Math.max(0, Math.floor((now - start) / 60_000));
}

function schedule(steps: StepOut[]) {
  return steps.map((step, index) => {
    const from = steps
      .slice(0, index)
      .reduce((sum, before) => sum + before.minutes, 0);
    return { step, from, to: from + step.minutes };
  });
}

function pathTimes(competencies: CompetencyOut[]) {
  return competencies.map((competency, index) => {
    const from = competencies
      .slice(0, index)
      .reduce((sum, before) => sum + before.minutes, 0);
    return { competency, from, to: from + competency.minutes };
  });
}

type PathTime = ReturnType<typeof pathTimes>[number];

type PathProps = {
  competency: string;
  steps: StepOut[];
  finished: Set<string>;
  greyed: Set<string>;
  onLeave: () => void;
};

function PathStepTitle({ step }: { step: StepOut }) {
  return (
    <>
      {step.title}
      {step.optional && (
        <span className="text-muted-foreground"> (optional)</span>
      )}
      {step.waits_for && (
        <span
          className="text-muted-foreground"
          data-testid={`waits-${step.id}`}
        >
          {" "}
          (after {step.waits_for.title})
        </span>
      )}
    </>
  );
}

function PathStep({
  step,
  from,
  to,
  offset,
  done,
  greyed,
  onLeave,
}: ReturnType<typeof schedule>[number] & {
  onLeave: () => void;
  offset: number;
  done: boolean;
  greyed: boolean;
}) {
  return (
    <li
      data-testid={`path-${step.id}`}
      data-finished={done}
      data-greyed={greyed}
      className={cn("flex items-start gap-2", greyed && "opacity-40")}
    >
      <span className="mt-0.5 w-4 shrink-0">
        {done && <Check aria-label="finished" className="size-4" />}
      </span>
      <a
        className="flex-1 hover:underline"
        href={`#${step.id}`}
        onClick={onLeave}
      >
        <PathStepTitle step={step} />
      </a>
      {step.minutes > 0 && (
        <span className="text-muted-foreground tabular-nums">
          {clock(offset + from)}–{clock(offset + to)}
        </span>
      )}
    </li>
  );
}

function PathSection({
  competency,
  steps,
  finished,
  greyed,
  offset,
  onLeave,
}: PathProps & { offset: number }) {
  return (
    <section className="rounded-lg border p-4">
      <h2 className="font-semibold">Your path in {competency}</h2>
      <ol className="mt-2 flex flex-col gap-1 text-sm">
        {schedule(steps).map((slot) => (
          <PathStep
            key={slot.step.id}
            {...slot}
            offset={offset}
            onLeave={onLeave}
            done={finished.has(slot.step.id)}
            greyed={greyed.has(slot.step.id)}
          />
        ))}
      </ol>
    </section>
  );
}

function PlanSection({
  competency,
  evidencePlan,
}: {
  competency: string;
  evidencePlan: string;
}) {
  return (
    <section className="rounded-lg border p-4 text-sm">
      <h2 className="font-semibold">Your Evidence Plan</h2>
      {evidencePlan ? (
        <p
          data-testid="path-plan"
          className="mt-2 max-h-64 overflow-y-auto whitespace-pre-wrap"
        >
          {evidencePlan}
        </p>
      ) : (
        <p className="mt-2 text-muted-foreground">
          It fills as you send your Self-assessment, at the end of {competency}.
        </p>
      )}
    </section>
  );
}

function TimeSection({
  mine,
  times,
  startedAt,
}: {
  mine: PathTime;
  times: PathTime[];
  startedAt: number;
}) {
  const spent = useMinutesSince(startedAt);
  return (
    <section className="rounded-lg border p-4 text-sm">
      <h2 className="font-semibold">Time</h2>
      <p data-testid="time-spent">
        You have spent {spent} min on {mine.competency.id}, out of{" "}
        {mine.competency.minutes}.
      </p>
      <p className="mt-2 text-muted-foreground" data-testid="time-session">
        The session:{" "}
        {times
          .map(
            (time) =>
              `${time.competency.id} ${clock(time.from)}–${clock(time.to)}`
          )
          .join(", ")}
        , {clock(times.at(-1)?.to ?? 0)} in all.
      </p>
    </section>
  );
}

export function PathPanels({
  startedAt,
  evidencePlan,
  currentStep,
  ...path
}: PathProps & {
  competencies: CompetencyOut[];
  startedAt: number;
  evidencePlan: string;
  currentStep: string | undefined;
}) {
  const { competencies, ...ownPath } = path;
  const { competency } = ownPath;
  const times = pathTimes(competencies);
  const mine = times.find((time) => time.competency.id === competency);
  if (!mine) throw new Error(`No Competency ${competency} in the Course`);
  return (
    <div className="mx-auto grid max-w-[96rem] grid-cols-[minmax(0,1fr)] items-start gap-4 lg:grid-cols-2">
      <PathSection {...ownPath} offset={mine.from} />
      <EvidencePanelView
        competency={competency}
        onMyWorkMissing={() => {
          ownPath.onLeave();
          if (currentStep) openQuestion(currentStep);
        }}
      />
      <PlanSection competency={competency} evidencePlan={evidencePlan} />
      <TimeSection mine={mine} times={times} startedAt={startedAt} />
    </div>
  );
}
