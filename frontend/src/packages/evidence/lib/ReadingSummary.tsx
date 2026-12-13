import type { ReactNode } from "react";
import type { EvidencePanel } from "@/client";
import { type ReadPoint, type Status, byPoint, rowStatus } from "./byPoint";
import { anotherLink } from "./panel";

type Entry = { id: string; status: Status };

function entries(panel: EvidencePanel, points: ReadPoint[]) {
  const { rows, beyondThePoints } = byPoint(panel, points);
  return {
    perPoint: rows.map((row) => ({ id: row.point.id, status: rowStatus(row) })),
    beyond: beyondThePoints.map(({ status, line }) => ({
      id: line.point,
      status,
    })),
  };
}

const withStatus = (all: Entry[], status: Status) =>
  all.filter((entry) => entry.status === status).map((entry) => entry.id);

const ids = (all: Entry[], status: Status) =>
  withStatus(all, status).join(", ");

const pointCount = (count: number) =>
  `${count} ${count === 1 ? "point" : "points"}`;

const OTHER_STATUSES: [Status, string][] = [
  ["received", "Received from the course on"],
  ["nothing_found", "Nothing found yet on"],
  ["not_visible", "To show at the Eval:"],
  ["not_looked_for", "Not looked for:"],
];

function perPointSentences(perPoint: Entry[]): string[] {
  const found = withStatus(perPoint, "found");
  const total = pointCount(perPoint.length);
  const said = [];
  if (found.length > 0)
    said.push(`Found on ${found.length} of ${total}: ${found.join(", ")}.`);
  else if (perPoint.some((entry) => entry.status !== "not_looked_for"))
    said.push(`Found on none of the ${total} yet.`);
  for (const [status, words] of OTHER_STATUSES) {
    const listed = ids(perPoint, status);
    if (listed) said.push(`${words} ${listed}.`);
  }
  return said;
}

function beyondSentences(beyond: Entry[], withPoints: boolean): string[] {
  const found = ids(beyond, "found");
  const received = ids(beyond, "received");
  if (withPoints)
    return found ? [`Also found, beyond these points: ${found}.`] : [];
  return [
    ...(found ? [`Found on ${found}.`] : []),
    ...(received ? [`Received from the course on ${received}.`] : []),
  ];
}

function notReadHereSentences(perPoint: Entry[]): string[] {
  const notRead = ids(perPoint, "not_visible");
  return notRead ? [`Not read here: ${notRead}.`] : [];
}

export function ReadingSummary({
  panel,
  points,
  detailLink,
}: {
  panel: EvidencePanel;
  points: ReadPoint[];
  detailLink: ReactNode;
}) {
  const { perPoint, beyond } = entries(panel, points);
  const said = anotherLink(panel)
    ? notReadHereSentences(perPoint)
    : [
        ...perPointSentences(perPoint),
        ...beyondSentences(beyond, perPoint.length > 0),
      ];
  if (said.length === 0) return null;
  return (
    <p data-testid="evidence-panel-summary">
      {said.join(" ")} {detailLink}
    </p>
  );
}
