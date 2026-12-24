import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { type CanDoIn, EvalService } from "@/client";
import { type CanDoDraft, canDoDrafts } from "@/packages/shared/drafts";

const ENDING_KEY = ["eval", "ending"];

export function useEnding() {
  return useQuery({
    queryKey: ENDING_KEY,
    queryFn: async () => (await EvalService.ending()).data,
  });
}

export function useCanDoDraft(studentId: number) {
  const [draft, setDraft] = useState(() => canDoDrafts.get(studentId));
  const change = (changed: Partial<CanDoDraft>) => {
    const next = { ...draft, ...changed };
    canDoDrafts.set(studentId, next);
    setDraft(next);
  };
  return { draft, change };
}

export function useSendCanDo(studentId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: CanDoIn) =>
      (await EvalService.sendCanDo({ body })).data,
    onSuccess: (ending) => {
      canDoDrafts.forget(studentId);
      queryClient.setQueryData(ENDING_KEY, ending);
    },
    onError: () => queryClient.invalidateQueries({ queryKey: ENDING_KEY }),
  });
}
