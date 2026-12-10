import type {
  EvidencePanel,
  FoundPoint,
  NothingFound,
  NotVisible,
  PointBlock,
  ReceivedPoint,
} from "@/client";

export type ReadPoint = Pick<PointBlock, "id" | "band" | "statement_html">;

export type PointReading =
  | { status: "found"; line: FoundPoint }
  | { status: "received"; line: ReceivedPoint }
  | { status: "nothing_found"; line: NothingFound }
  | { status: "not_visible"; line: NotVisible };

export type Status = PointReading["status"] | "not_looked_for";

function readings(panel: EvidencePanel): PointReading[] {
  return [
    ...panel.found.map((line) => ({ status: "found" as const, line })),
    ...panel.received.map((line) => ({ status: "received" as const, line })),
    ...panel.nothing_found.map((line) => ({
      status: "nothing_found" as const,
      line,
    })),
    ...panel.not_visible.map((line) => ({
      status: "not_visible" as const,
      line,
    })),
  ];
}

export type PointRow = { point: ReadPoint; reading: PointReading | null };

export const rowStatus = ({ reading }: PointRow): Status =>
  reading?.status ?? "not_looked_for";

type Shown = Extract<PointReading, { status: "found" | "received" }>;

export type ByPoint = {
  rows: PointRow[];
  beyondThePoints: Shown[];
};

const isShown = (reading: PointReading): reading is Shown =>
  reading.status === "found" || reading.status === "received";

export function byPoint(panel: EvidencePanel, points: ReadPoint[]): ByPoint {
  const all = readings(panel);
  const ids = new Set(points.map((point) => point.id));
  return {
    rows: points.map((point) => ({
      point,
      reading: all.find(({ line }) => line.point === point.id) ?? null,
    })),
    beyondThePoints: all
      .filter(({ line }) => !ids.has(line.point))
      .filter(isShown),
  };
}

export function foundLinks(rows: PointRow[]): Record<string, string> {
  const out: Record<string, string> = {};
  for (const { point, reading } of rows) {
    if (reading?.status !== "found") continue;
    const link = reading.line.facts.find((fact) => fact.link)?.link;
    if (link) out[point.id] = link;
  }
  return out;
}
