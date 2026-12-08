import { useQuery } from "@tanstack/react-query";
import { PracticeService } from "@/client";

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
