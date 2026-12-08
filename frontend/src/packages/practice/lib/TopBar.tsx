import { ChevronDown } from "lucide-react";
import { type ComponentProps, type RefObject, useEffect, useRef } from "react";
import type { StepOut } from "@/client";
import { cn } from "@/lib/utils";
import { PathPanels } from "./PathPanels";

function Segment({
  step,
  number,
  finished,
  greyed,
  current,
  onLeave,
}: {
  step: StepOut;
  number: number;
  finished: boolean;
  greyed: boolean;
  current: boolean;
  onLeave: () => void;
}) {
  return (
    <li className="min-w-6" style={{ flexGrow: step.minutes, flexBasis: 0 }}>
      <a
        href={`#${step.id}`}
        onClick={onLeave}
        title={step.title}
        aria-label={`${number}. ${step.title}${finished ? ", finished" : ""}`}
        aria-current={current ? "step" : undefined}
        className={cn(
          "flex h-6 items-center justify-center rounded bg-secondary text-xs text-muted-foreground",
          step.optional && "border border-dashed",
          greyed && "opacity-50",
          finished && "bg-emerald-700 text-white",
          current && !finished && "bg-blue-700 text-white"
        )}
      >
        {number}
      </a>
    </li>
  );
}

function useCloseOnEscape(fold: RefObject<HTMLDetailsElement | null>) {
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== "Escape" || !fold.current?.open) return;
      fold.current.open = false;
      fold.current.querySelector("summary")?.focus();
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [fold]);
}

export function TopBar(
  props: Omit<ComponentProps<typeof PathPanels>, "onLeave">
) {
  const { competency, steps, finished, greyed, currentStep } = props;
  const fold = useRef<HTMLDetailsElement>(null);
  const close = () => {
    if (fold.current) fold.current.open = false;
  };
  useCloseOnEscape(fold);
  return (
    <aside
      aria-label="Your path"
      className="sticky top-0 z-10 h-(--path-bar) border-b bg-background"
    >
      <div className="mx-auto flex h-full max-w-[96rem] items-center gap-3 px-6">
        <span className="font-semibold">{competency}</span>
        <ol className="flex min-w-0 flex-1 gap-1">
          {steps.map((step, index) => (
            <Segment
              key={step.id}
              step={step}
              number={index + 1}
              finished={finished.has(step.id)}
              greyed={greyed.has(step.id)}
              current={step.id === currentStep}
              onLeave={close}
            />
          ))}
        </ol>
        <details ref={fold} className="group text-sm">
          <summary className="flex cursor-pointer list-none items-center gap-1 rounded-md border px-2 py-1">
            <span className="max-sm:sr-only">Path, evidence and time</span>
            <ChevronDown
              aria-hidden="true"
              className="size-4 group-open:rotate-180"
            />
          </summary>
          <div className="absolute inset-x-0 top-full max-h-[calc(100dvh-var(--path-bar))] overflow-y-auto border-b bg-background p-6 shadow-lg">
            <PathPanels {...props} onLeave={close} />
          </div>
        </details>
      </div>
    </aside>
  );
}
