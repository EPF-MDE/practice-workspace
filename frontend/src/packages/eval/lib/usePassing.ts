import { useMutation } from "@tanstack/react-query";
import { EvalService, type EvalScreenOut, type Screen } from "@/client";

type BeforeTheFirstQuestion = Extract<Screen, "rules" | "sample">;

export function usePassing(
  screen: BeforeTheFirstQuestion,
  onPassed: (next: EvalScreenOut) => void
) {
  return useMutation({
    mutationFn: async () =>
      (await EvalService.passScreen({ body: { screen } })).data,
    onSuccess: onPassed,
  });
}
