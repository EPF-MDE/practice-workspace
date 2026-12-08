import { queryOptions } from "@tanstack/react-query";
import { PracticeService } from "@/client";
import { pathKey } from "@/packages/shared/pathKeys";

export const pageQuery = (competency: string) =>
  queryOptions({
    queryKey: pathKey(competency),
    queryFn: async () =>
      (await PracticeService.competencyPage({ path: { competency } })).data,
  });
