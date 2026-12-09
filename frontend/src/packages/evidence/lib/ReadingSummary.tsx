import type { ReactNode } from "react";
import type { EvidencePanel } from "@/client";
import { type ReadPoint, type Status, byPoint } from "./byPoint";

type Entry = { id: string; status: Status | "not_looked_for" };

function entries(panel: EvidencePanel, points: ReadPoint[]) {
  const { rows, beyondThePoints } = byPoint(panel, points);
  const whole = beyondThePoints.map(({ status, line }) => ({
    id: line.point,
    status,
  }));
  if (rows.length === 0) return { perPoint: whole, whole: [] };
  return {
    perPoint: rows.map(({ point, reading }) => ({
      id: point.id,
      status: reading?.status ?? ("not_looked_for" as const),
    })),
    whole,
  };
}

const ids = (all: Entry[], status: Entry["status"]) =>
  all
    .filter((entry) => entry.status === status)
    .map((entry) => entry.id)
    .join(", ");

function sentences(perPoint: Entry[], whole: Entry[]): string[] {
  const found = perPoint.filter((entry) => entry.status === "found");
  const total = perPoint.length;
  const lookedFor = perPoint.some((entry) => entry.status !== "not_looked_for");
  const said = [];
  if (found.length > 0)
    said.push(
      `Found on ${found.length} of ${total} ${total === 1 ? "point" : "points"}: ${ids(perPoint, "found")}.`
    );
  else if (lookedFor)
    said.push(
      `Found on none of the ${total} ${total === 1 ? "point" : "points"} yet.`
    );
  const also: [Entry["status"], string][] = [
    ["received", "Received from the course on"],
    ["nothing_found", "Nothing yet on"],
    ["not_visible", "To show at the Eval:"],
    ["not_looked_for", "Not looked for:"],
  ];
  for (const [status, words] of also) {
    const listed = ids(perPoint, status);
    if (listed) said.push(`${words} ${listed}.`);
  }
  const wholeFound = ids(whole, "found");
  if (wholeFound) said.push(`Also found, beyond these points: ${wholeFound}.`);
  return said;
}

export function ReadingSummary({
  panel,
  points,
  detailLink,
}: {
  panel: EvidencePanel;
  points: ReadPoint[];
  detailLink?: ReactNode;
}) {
  const { perPoint, whole } = entries(panel, points);
  if (perPoint.length === 0) return null;
  return (
    <p data-testid="evidence-panel-summary">
      {sentences(perPoint, whole).join(" ")} {detailLink}
    </p>
  );
}
