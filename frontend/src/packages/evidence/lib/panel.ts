import { useQuery } from "@tanstack/react-query";
import { PracticeService } from "@/client";
import { type PointRow, type ReadPoint, byPoint, foundLinks } from "./byPoint";

export const evidencePanelsKey = ["evidence-panel"];

export const evidencePanelKey = (competency: string) => [
  ...evidencePanelsKey,
  competency,
];

let lastAsked: Promise<unknown> = Promise.resolve();

function afterTheLastAsked<Panel>(ask: () => Promise<Panel>): Promise<Panel> {
  const answer = lastAsked.then(ask, ask);
  lastAsked = answer;
  return answer;
}

export function useEvidencePanel(competency: string) {
  return useQuery({
    queryKey: evidencePanelKey(competency),
    queryFn: () =>
      afterTheLastAsked(
        async () =>
          (await PracticeService.evidencePanelView({ path: { competency } }))
            .data
      ),
  });
}

export type ReadingByPoint = {
  rows: Record<string, PointRow>;
  found: Record<string, string>;
};

export function useReadingByPoint(
  competency: string,
  points: ReadPoint[]
): ReadingByPoint {
  const { data } = useEvidencePanel(competency);
  const rows = data && !data.unavailable ? byPoint(data, points).rows : [];
  return {
    rows: Object.fromEntries(rows.map((row) => [row.point.id, row])),
    found: foundLinks(rows),
  };
}
