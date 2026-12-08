import { Link } from "@tanstack/react-router";
import { House } from "lucide-react";
import type { CompetencyOut, StepOut } from "@/client";
import { cn } from "@/lib/utils";
import { clock, schedule, useMinutesSince } from "./time";

type Slot = {
  step: StepOut;
  number: number;
  opens: string;
  closes: string;
  passed: number;
  finished: boolean;
  greyed: boolean;
  current: boolean;
};

function stepLabel({ step, opens, closes }: Slot) {
  return [
    step.title,
    step.optional && " (optional)",
    step.waits_for && ` (after ${step.waits_for.title})`,
    `, ${step.minutes > 0 ? `${opens}–${closes}` : opens}`,
  ]
    .filter(Boolean)
    .join("");
}

function BoxLink({ slot }: { slot: Slot }) {
  const { step, number, finished, greyed, current } = slot;
  const label = stepLabel(slot);
  return (
    <a
      href={`#${step.id}`}
      title={label}
      aria-label={`${number}. ${label}${finished ? ", finished" : ""}`}
      aria-current={current ? "step" : undefined}
      className={cn(
        "flex h-6 items-center justify-center rounded bg-secondary text-xs text-muted-foreground",
        step.optional && "border border-dashed border-neutral-400",
        greyed && "bg-secondary/50",
        finished && "bg-emerald-700 text-white",
        current && !finished && "bg-blue-700 text-white"
      )}
    >
      {number}
    </a>
  );
}

function Box({ slot, late }: { slot: Slot; late: boolean }) {
  const { step, opens, closes, passed, finished, greyed, current } = slot;
  return (
    <li
      data-testid={`path-${step.id}`}
      data-finished={finished}
      data-greyed={greyed}
      className="group @container min-w-6"
      style={{ flexGrow: step.minutes, flexBasis: 0 }}
    >
      <BoxLink slot={slot} />
      <div className="mt-1 -mr-1 h-1.5 bg-neutral-200 group-last:mr-0">
        <div
          data-testid="passed"
          className={cn("h-full", late ? "bg-amber-500" : "bg-neutral-800")}
          style={{ width: `${passed * 100}%` }}
        />
      </div>
      <span
        className={cn(
          "mt-0.5 block text-center text-[0.625rem] whitespace-nowrap text-muted-foreground tabular-nums @min-[4rem]:text-[0.6875rem]",
          current && "font-semibold text-foreground"
        )}
      >
        {opens}
        {step.minutes > 0 && (
          <span className="hidden @min-[3.75rem]:inline">–{closes}</span>
        )}
      </span>
    </li>
  );
}

function TimeSpent({ spent, minutes }: { spent: number; minutes: number }) {
  const over = spent - minutes;
  return (
    <p
      data-testid="time-spent"
      className={cn(
        "ml-auto text-sm whitespace-nowrap tabular-nums sm:order-3 sm:min-w-24 sm:text-right",
        over > 0 && "text-amber-800"
      )}
    >
      <strong>{spent}</strong> of {minutes} min
      {over > 0 && (
        <>
          <span className="sm:sr-only">, </span>
          <span className="sm:block sm:text-xs">{over} min over</span>
        </>
      )}
    </p>
  );
}

function passedShare(minutes: number, sinceItsStart: number) {
  if (minutes === 0) return sinceItsStart >= 0 ? 1 : 0;
  return Math.min(1, Math.max(0, sinceItsStart / minutes));
}

type Props = {
  competency: string;
  competencies: CompetencyOut[];
  steps: StepOut[];
  finished: Set<string>;
  greyed: Set<string>;
  currentStep: string | undefined;
  startedAt: number;
};

function barTimes(props: Props, spent: number) {
  const { competency, competencies, steps } = props;
  const mine = schedule(competencies).find(
    ({ item }) => item.id === competency
  );
  if (!mine) throw new Error(`No Competency ${competency} in the Course`);
  const slots = schedule(steps).map(({ item: step, from, to }, index) => ({
    step,
    number: index + 1,
    opens: clock(mine.from + from),
    closes: clock(mine.from + to),
    passed: passedShare(step.minutes, spent - from),
    finished: props.finished.has(step.id),
    greyed: props.greyed.has(step.id),
    current: step.id === props.currentStep,
  }));
  return { slots, minutes: mine.item.minutes };
}

export function TopBar(props: Props) {
  const spent = useMinutesSince(props.startedAt);
  const { slots, minutes } = barTimes(props, spent);
  return (
    <aside
      aria-label="Your path"
      className="sticky top-0 z-10 h-(--path-bar) border-b bg-background"
    >
      <div className="mx-auto flex h-full max-w-[96rem] flex-wrap content-center items-center gap-x-4 gap-y-1 px-6">
        <Link
          to="/"
          aria-label="Home page"
          title="Home page"
          className="rounded p-1 hover:bg-secondary"
        >
          <House aria-hidden="true" className="size-4" />
        </Link>
        <span className="font-semibold">{props.competency}</span>
        <TimeSpent spent={spent} minutes={minutes} />
        <ol className="flex min-w-0 basis-full gap-1 sm:order-2 sm:flex-1 sm:basis-0">
          {slots.map((slot) => (
            <Box key={slot.step.id} slot={slot} late={spent > minutes} />
          ))}
        </ol>
      </div>
    </aside>
  );
}
