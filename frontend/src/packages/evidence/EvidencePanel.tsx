import { useMutation, useQueryClient } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import type { ReactNode } from "react";
import { type EvidencePanel, PracticeService } from "@/client";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { errorMessage } from "@/packages/shared/errorMessage";
import {
  anotherLink,
  evidencePanelKey,
  saysEachPoint,
  useEvidencePanel,
} from "./lib/panel";
import { NewTabLink } from "./lib/NewTabLink";
import type { ReadPoint } from "./lib/byPoint";
import { ReadingAbovePoints } from "./lib/ReadingByPoint";
import { ReadingSummary } from "./lib/ReadingSummary";
import { Sentence } from "./lib/Sentence";

export { evidencePanelsKey } from "./lib/panel";
export { useReadingOfEachPoint } from "./lib/ReadingByPoint";

function when(iso: string | null | undefined) {
  return iso ? new Date(iso).toLocaleString() : "never";
}

function useRefresh(competency: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () =>
      (await PracticeService.refreshEvidencePanel({ path: { competency } }))
        .data,
    onSuccess: (fresh) =>
      queryClient.setQueryData(evidencePanelKey(competency), fresh),
  });
}

type PanelViewProps = {
  competency: string;
  points: ReadPoint[];
  shows: Shows;
  over: boolean;
  onMyWorkMissing: () => void;
  children?: ReactNode;
};

export function EvidencePanelView({
  competency,
  points,
  shows,
  over,
  onMyWorkMissing,
  children,
}: PanelViewProps) {
  const panel = useEvidencePanel(competency);
  const refresh = useRefresh(competency);

  return (
    <section
      aria-label={`Your Evidence Project for ${competency}`}
      data-testid="evidence-panel"
      className="flex flex-col gap-2 rounded-lg border p-4 text-sm"
    >
      <h2 className="font-semibold">
        What the Reading Day would find on your Evidence Project
      </h2>
      {panel.isPending && <p>Reading your Evidence Project…</p>}
      {panel.isError && (
        <p role="alert">
          Your Evidence Project's panel cannot be shown just now.
        </p>
      )}
      {panel.data && (
        <PanelBody
          panel={panel.data}
          points={points}
          shows={shows}
          over={over}
          onMyWorkMissing={onMyWorkMissing}
          refreshing={refresh.isPending}
          onRefresh={() => refresh.mutate()}
        />
      )}
      {refresh.isError && (
        <p role="alert" className="text-destructive">
          {errorMessage(refresh.error)}
        </p>
      )}
      {children}
    </section>
  );
}

type Shows = { by: "point" } | { by: "summary"; detailLink: ReactNode };

function PanelFindings({
  panel,
  points,
  shows,
}: {
  panel: EvidencePanel;
  points: ReadPoint[];
  shows: Shows;
}) {
  return (
    <>
      {panel.empty_text && (
        <p data-testid="evidence-panel-empty" className="rounded-md border p-2">
          {panel.empty_text}
        </p>
      )}
      {saysEachPoint(panel) &&
        (shows.by === "point" ? (
          <ReadingAbovePoints panel={panel} points={points} />
        ) : (
          <ReadingSummary
            panel={panel}
            points={points}
            detailLink={shows.detailLink}
          />
        ))}
    </>
  );
}

type PanelBodyProps = {
  panel: EvidencePanel;
  points: ReadPoint[];
  shows: Shows;
  over: boolean;
  onMyWorkMissing: () => void;
  refreshing: boolean;
  onRefresh: () => void;
};

function PanelActions({
  over,
  onMyWorkMissing,
  refreshing,
  onRefresh,
}: Omit<PanelBodyProps, "panel" | "points" | "shows">) {
  return (
    <div className="flex flex-wrap items-center gap-3">
      {over ? (
        <p data-testid="evidence-panel-over">
          The Reading Day has passed: you can no longer refresh this reading.
        </p>
      ) : (
        <Button
          size="sm"
          variant="outline"
          disabled={refreshing}
          onClick={onRefresh}
        >
          <RefreshCw className={cn("size-4", refreshing && "animate-spin")} />
          Refresh
        </Button>
      )}
      <button type="button" className="underline" onClick={onMyWorkMissing}>
        My work doesn't show here
      </button>
    </div>
  );
}

function PanelBody({ panel, points, shows, ...actions }: PanelBodyProps) {
  const link = anotherLink(panel);
  return (
    <>
      <div className="flex flex-col gap-2">
        {link && (
          <p data-testid="evidence-panel-project" className="break-all">
            <NewTabLink href={link}>{link}</NewTabLink>
          </p>
        )}
        {panel.evidence_project && (
          <p className="text-muted-foreground">
            <code data-testid="evidence-panel-project">
              {panel.evidence_project}
            </code>
            , read{" "}
            <span data-testid="evidence-panel-facts-computed-at">
              {when(panel.facts_computed_at)}
            </span>
            ; last checked for a push{" "}
            <span data-testid="evidence-panel-last-checked-at">
              {when(panel.last_checked_at)}
            </span>
            .
          </p>
        )}
        {panel.unavailable && (
          <output data-testid="evidence-panel-unavailable" className="block">
            <Sentence text={panel.unavailable} />
          </output>
        )}
        <PanelFindings panel={panel} points={points} shows={shows} />
      </div>
      <PanelActions {...actions} />
    </>
  );
}

export function openQuestion(stepId: string) {
  const details = document.getElementById(`${stepId}-question`);
  if (!(details instanceof HTMLDetailsElement)) return;
  details.open = true;
  details.scrollIntoView({ block: "center" });
  details.querySelector("textarea")?.focus();
}
