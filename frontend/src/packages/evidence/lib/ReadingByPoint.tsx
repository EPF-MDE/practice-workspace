import type { ReactNode } from "react";
import type { EvidencePanel } from "@/client";
import {
  type ByPoint,
  type PointReading,
  type PointRow,
  type ReadPoint,
  byPoint,
  foundLinks,
  rowStatus,
} from "./byPoint";
import { LinkCheckLines } from "./LinkCheckLines";
import { saysEachPoint, useEvidencePanel } from "./panel";
import {
  ChangedFilesFacts,
  FoundFacts,
  FoundLine,
  NotSeen,
  ReceivedFacts,
  ReceivedLine,
  ToGetThere,
} from "./PointLines";

const NOT_LOOKED_FOR =
  "The Repository reading does not look for this point: your Evidence Plan can say where it shows.";

function BeyondThePointsLine({
  reading,
}: {
  reading: ByPoint["beyondThePoints"][number];
}) {
  return reading.status === "found" ? (
    <FoundLine point={reading.line} />
  ) : (
    <ReceivedLine point={reading.line} />
  );
}

function WhatTheReadingSays({
  id,
  reading,
}: {
  id: string;
  reading: PointReading | null;
}) {
  if (reading === null)
    return (
      <p data-testid={`not-looked-for-${id}`} className="text-muted-foreground">
        {NOT_LOOKED_FOR}
      </p>
    );
  switch (reading.status) {
    case "found":
      return (
        <div data-testid={`found-${id}`}>
          <FoundFacts point={reading.line} />
        </div>
      );
    case "received":
      return (
        <div data-testid={`received-${id}`} className="flex flex-col gap-1">
          <ReceivedFacts point={reading.line} />
        </div>
      );
    case "nothing_found":
      return (
        <div
          data-testid={`nothing-found-${id}`}
          className="flex flex-col text-muted-foreground"
        >
          <span>Nothing found yet.</span>
          <ToGetThere point={reading.line} />
          <NotSeen text={reading.line.not_seen} />
        </div>
      );
    case "not_visible":
      return (
        <div
          data-testid={`not-visible-${id}`}
          className="text-muted-foreground"
        >
          {reading.line.text}
        </div>
      );
  }
}

function PointReadingView({ row }: { row: PointRow }) {
  return (
    <div
      data-testid={`reading-${row.point.id}`}
      data-status={rowStatus(row)}
      className="border-l-2 pl-3 text-sm"
    >
      <WhatTheReadingSays id={row.point.id} reading={row.reading} />
    </div>
  );
}

export function ReadingAbovePoints({
  panel,
  points,
}: {
  panel: EvidencePanel;
  points: ReadPoint[];
}) {
  const { beyondThePoints } = byPoint(panel, points);
  const changedFiles = panel.changed_files;
  return (
    <>
      {changedFiles.length > 0 && <ChangedFilesFacts facts={changedFiles} />}
      {beyondThePoints.length > 0 && (
        <ul
          aria-label="Found beyond the Competency's points"
          className="flex flex-col gap-2"
        >
          {beyondThePoints.map((reading) => (
            <BeyondThePointsLine key={reading.line.point} reading={reading} />
          ))}
        </ul>
      )}
      {panel.not_judged && changedFiles.length > 0 && (
        <p
          data-testid="evidence-panel-not-judged"
          className="text-muted-foreground"
        >
          {panel.not_judged}
        </p>
      )}
      {panel.nothing_found_text && (
        <p
          data-testid="evidence-panel-looked-for"
          className="text-muted-foreground"
        >
          {panel.nothing_found_text}
        </p>
      )}
    </>
  );
}

export type ReadingOfEachPoint = {
  readingOf: (point: string) => ReactNode;
  foundLinks: Record<string, string>;
};

export function useReadingOfEachPoint(
  competency: string,
  points: ReadPoint[]
): ReadingOfEachPoint {
  const { data } = useEvidencePanel(competency);
  const rows = data && saysEachPoint(data) ? byPoint(data, points).rows : [];
  return {
    readingOf: (point) => {
      const row = rows.find((one) => one.point.id === point);
      const check = data?.link_checks?.find((one) => one.point === point);
      if (!row && !check) return undefined;
      return (
        <div className="flex flex-col gap-2">
          {row && <PointReadingView row={row} />}
          {check && <LinkCheckLines check={check} />}
        </div>
      );
    },
    foundLinks: foundLinks(rows),
  };
}
