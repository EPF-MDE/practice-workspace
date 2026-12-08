import { type UseQueryResult, useQueries } from "@tanstack/react-query";
import { type CSSProperties, Fragment, useState } from "react";
import type { CompetencyOut, CompetencyPage } from "@/client";
import { cn } from "@/lib/utils";
import { lastPath } from "@/packages/shared/drafts";
import { OpenCompetency } from "./lib/home/OpenCompetency";
import { pageQuery } from "./lib/pageQuery";
import { isSent } from "./lib/progress";
import { clock, schedule } from "./lib/time";

function sentSoFar(page: CompetencyPage) {
  const { steps, evidence_plan: plan } = page;
  if (!plan && !page.self_assessment && !steps.some(isSent))
    return "Nothing sent yet";
  const transfers = steps.filter(({ kind }) => kind === "transfer");
  const states = [];
  if (transfers.length > 0)
    states.push(
      transfers.every(isSent) ? "Transfer sent" : "Transfer not sent yet"
    );
  if (plan)
    states.push(`Evidence Plan ${plan.confirmed ? "confirmed" : "sent"}`);
  else if (steps.some(({ kind }) => kind === "closing"))
    states.push("Evidence Plan not sent yet");
  return states.join(", ") || "Started";
}

function stateOf(page: UseQueryResult<CompetencyPage>) {
  if (page.data) return sentSoFar(page.data);
  return page.isError ? "Cannot be shown just now" : "Loading…";
}

function Chooser({
  time: { item: competency, from, to },
  state,
  open,
  onOpen,
}: {
  time: ReturnType<typeof schedule<CompetencyOut>>[number];
  state: string;
  open: boolean;
  onOpen: () => void;
}) {
  return (
    <button
      type="button"
      aria-expanded={open}
      onClick={onOpen}
      className={cn(
        "flex w-full cursor-pointer flex-col gap-1 rounded-lg border p-3 text-left text-sm hover:bg-secondary",
        open && "border-foreground bg-secondary"
      )}
    >
      <span className="flex justify-between">
        <strong>{competency.id}</strong>{" "}
        <span className="text-muted-foreground tabular-nums">
          {clock(from)}–{clock(to)}
        </span>
      </span>{" "}
      <span>{competency.title}</span>{" "}
      <span className="text-xs text-muted-foreground">{state}</span>
    </button>
  );
}

export function Home({
  studentId,
  competencies,
}: {
  studentId: number;
  competencies: CompetencyOut[];
}) {
  const [chosen, setChosen] = useState(() => lastPath.get(studentId));
  const pages = useQueries({
    queries: competencies.map(({ id }) => pageQuery(id)),
  });
  const open = competencies.find(({ id }) => id === chosen) ?? competencies[0];
  return (
    <div
      style={{ "--competencies": competencies.length } as CSSProperties}
      className="grid grid-cols-[minmax(0,1fr)] items-start gap-x-8 gap-y-3 md:grid-cols-[17rem_minmax(0,1fr)] md:grid-rows-[repeat(var(--competencies),auto)_1fr]"
    >
      {schedule(competencies).map((time, index) => {
        const page = pages[index];
        if (!page) return null;
        const { item } = time;
        return (
          <Fragment key={item.id}>
            <Chooser
              time={time}
              state={stateOf(page)}
              open={item === open}
              onOpen={() => setChosen(item.id)}
            />
            {item === open && (
              <OpenCompetency
                studentId={studentId}
                competency={item}
                page={page}
              />
            )}
          </Fragment>
        );
      })}
    </div>
  );
}
