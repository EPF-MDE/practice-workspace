import type { EvalScreenOut } from "@/client";
import { Button } from "@/components/ui/button";
import { ErrorAlert } from "./ErrorAlert";
import { usePassing } from "./usePassing";

export function Rules({
  rules,
  onPassed,
}: {
  rules: string;
  onPassed: (next: EvalScreenOut) => void;
}) {
  const passing = usePassing("rules", onPassed);
  return (
    <section data-testid="eval-rules" className="flex flex-col gap-4">
      <h2 className="text-xl font-semibold">The rules</h2>
      <p className="whitespace-pre-line">{rules}</p>
      <p className="text-sm text-muted-foreground">
        A sample question comes next, to try the page. Your first question, and
        its clock, start after it.
      </p>
      <Button
        type="button"
        className="self-start"
        disabled={passing.isPending}
        onClick={() => passing.mutate()}
      >
        I have read the rules
      </Button>
      <ErrorAlert error={passing.error} />
    </section>
  );
}
