import { useQuery } from "@tanstack/react-query";
import { type EvidencePanel, PracticeService } from "@/client";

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

export function anotherLink({ declaration }: EvidencePanel): string | null {
  return declaration?.host === "other" ? declaration.url : null;
}

export function saysEachPoint(panel: EvidencePanel): boolean {
  return !panel.unavailable || anotherLink(panel) !== null;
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
