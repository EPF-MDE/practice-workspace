import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  EvalService,
  type EvalScreenOut,
  type GroupSessionOut,
  type SoloSessionOut,
} from "@/client";
import { Button } from "@/components/ui/button";
import { ErrorAlert } from "./ErrorAlert";
import { usePassing } from "./usePassing";

export const SESSION_KEY = ["eval", "session"];
const QUESTION_KEY = ["eval", "question"];

function useSessionChange(change: () => Promise<GroupSessionOut | undefined>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: change,
    onSuccess: (session) => {
      if (session) queryClient.setQueryData(SESSION_KEY, session);
      queryClient.invalidateQueries({ queryKey: QUESTION_KEY });
    },
  });
}

export function StartSoloSession({
  solo,
  evalDay,
}: {
  solo: SoloSessionOut;
  evalDay: string;
}) {
  const starting = useSessionChange(
    async () => (await EvalService.startSoloSession()).data
  );
  if (solo.day_over)
    return (
      <p data-testid="eval-solo-session">
        The Instructor let you take the Eval in a Solo session, on {evalDay}:
        that date is over, so it can no longer start.
      </p>
    );
  if (!solo.can_start)
    return (
      <p data-testid="eval-solo-session">
        The Instructor lets you take the Eval in a Solo session, on your own:
        you can start it on {evalDay}, at the time you want.
      </p>
    );
  return (
    <section
      data-testid="eval-solo-session"
      className="flex flex-col gap-3 rounded-md border p-4"
    >
      <h2 className="text-lg font-semibold">Your Solo session</h2>
      <p>
        The Instructor lets you take the Eval on your own, today, at the time
        you want. Once you start, your Group's session no longer applies to you:
        you take your break yourself, once, between two Competencies, and your
        Eval ends after your last answer, or at midnight at the latest.
      </p>
      <Button
        type="button"
        className="self-start"
        disabled={starting.isPending}
        onClick={() => starting.mutate()}
      >
        Start my Eval
      </Button>
      <ErrorAlert error={starting.error} />
    </section>
  );
}

export function SoloBreak() {
  const ending = useSessionChange(
    async () => (await EvalService.endSoloBreak()).data
  );
  return (
    <section data-testid="eval-break" className="flex flex-col gap-3">
      <h2 className="text-xl font-semibold">Break</h2>
      <p>
        Your clock is stopped and no question is shown. Come back when you are
        ready: the next Competency starts then.
      </p>
      <Button
        type="button"
        className="self-start"
        disabled={ending.isPending}
        onClick={() => ending.mutate()}
      >
        I am back
      </Button>
      <ErrorAlert error={ending.error} />
    </section>
  );
}

export function BreakOffered({
  onPassed,
}: {
  onPassed: (next: EvalScreenOut) => void;
}) {
  const queryClient = useQueryClient();
  const carryingOn = usePassing("break-offered", onPassed);
  const breaking = useMutation({
    mutationFn: async () => (await EvalService.takeSoloBreak()).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: SESSION_KEY }),
  });
  return (
    <section data-testid="eval-break-offered" className="flex flex-col gap-3">
      <h2 className="text-xl font-semibold">A break, if you want one</h2>
      <p>
        You have finished a Competency. You may take your break now, once: your
        clock stops until you say you are back. Or carry on with the next
        Competency.
      </p>
      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          disabled={breaking.isPending || carryingOn.isPending}
          onClick={() => breaking.mutate()}
        >
          Take my break now
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={breaking.isPending || carryingOn.isPending}
          onClick={() => carryingOn.mutate()}
        >
          Carry on
        </Button>
      </div>
      <ErrorAlert error={breaking.error ?? carryingOn.error} />
    </section>
  );
}
