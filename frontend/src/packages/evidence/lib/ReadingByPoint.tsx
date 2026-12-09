import type { EvidencePanel } from "@/client";
import { Html } from "@/packages/shared/Html";
import {
  type ByPoint,
  type PointReading,
  type PointRow,
  type ReadPoint,
  byPoint,
  rowStatus,
} from "./byPoint";
import {
  FoundFacts,
  FoundLine,
  ReceivedFacts,
  ReceivedLine,
  ToGetThere,
} from "./PointLines";

const NOT_LOOKED_FOR =
  "The Repository reading does not look for this point: your Evidence Plan says where it shows.";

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
        <div data-testid={`nothing-found-${id}`} className="flex flex-col">
          <span>Nothing found yet.</span>
          <ToGetThere point={reading.line} />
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

function PointRowItem({ row }: { row: PointRow }) {
  const { point, reading } = row;
  return (
    <li
      data-testid={`reading-${point.id}`}
      data-status={rowStatus(row)}
      className="flex flex-col gap-1 rounded-md border p-3"
    >
      <span>
        <span className="font-semibold">{point.id}</span>{" "}
        <span className="text-muted-foreground">({point.band})</span>
      </span>
      <Html html={point.statement_html} />
      <WhatTheReadingSays id={point.id} reading={reading} />
    </li>
  );
}

export function ReadingByPoint({
  panel,
  points,
}: {
  panel: EvidencePanel;
  points: ReadPoint[];
}) {
  const { rows, beyondThePoints } = byPoint(panel, points);
  const foundBeyond = beyondThePoints.some(({ status }) => status === "found");
  return (
    <>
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
      {panel.not_judged && foundBeyond && (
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
      {rows.length > 0 && (
        <ol
          aria-label="The Repository reading, point by point"
          className="flex flex-col gap-2"
        >
          {rows.map((row) => (
            <PointRowItem key={row.point.id} row={row} />
          ))}
        </ol>
      )}
    </>
  );
}
