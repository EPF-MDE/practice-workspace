import { useMutation } from "@tanstack/react-query";
import { EvalService, type EvalScreenOut, type PassedIn } from "@/client";

export function usePassing(
  screen: PassedIn["screen"],
  onPassed: (next: EvalScreenOut) => void
) {
  return useMutation({
    mutationFn: async () =>
      (await EvalService.passScreen({ body: { screen } })).data,
    onSuccess: onPassed,
  });
}
