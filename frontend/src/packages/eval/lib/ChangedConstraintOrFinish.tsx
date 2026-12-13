import { useMutation } from "@tanstack/react-query";
import { type Choice, EvalService, type EvalScreenOut } from "@/client";
import { Button } from "@/components/ui/button";
import { errorMessage } from "@/packages/shared/errorMessage";

export function ChangedConstraintOrFinish({
  onChosen,
}: {
  onChosen: (next: EvalScreenOut) => void;
}) {
  const choosing = useMutation({
    mutationFn: async (choice: Choice) =>
      (await EvalService.chooseChangedConstraintOrFinish({ body: { choice } }))
        .data,
    onSuccess: onChosen,
  });
  return (
    <section
      data-testid="eval-changed-constraint-or-finish"
      className="flex flex-col gap-3"
    >
      <h2 className="text-xl font-semibold">
        One more question, if you want it
      </h2>
      <p>
        You have answered every Competency. The changed constraint is one last,
        optional question, for those aiming at the top Band. Taking it never
        counts against you: answer it, or finish now.
      </p>
      <div className="flex gap-3">
        <Button
          type="button"
          disabled={choosing.isPending}
          onClick={() => choosing.mutate("changed-constraint")}
        >
          Take the changed constraint
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={choosing.isPending}
          onClick={() => choosing.mutate("finish")}
        >
          Finish
        </Button>
      </div>
      {choosing.error && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(choosing.error)}
        </p>
      )}
    </section>
  );
}
