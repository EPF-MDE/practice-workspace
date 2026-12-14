import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import type { DefocusOut } from "@/client";
import { Button } from "@/components/ui/button";
import { errorMessage } from "@/packages/shared/errorMessage";
import { minutesAndSeconds } from "./minutesAndSeconds";

export function interruption(
  {
    defocus,
    elsewhere,
    explain,
  }: {
    defocus: DefocusOut;
    elsewhere: string | null;
    explain: (reason: string) => Promise<void>;
  },
  key: string
) {
  if (elsewhere !== null)
    return (
      <p role="alert" data-testid="eval-open-elsewhere">
        {elsewhere}
      </p>
    );
  if (defocus.asks_why_seconds === null) return null;
  return (
    <DefocusPanel
      key={key}
      seconds={defocus.asks_why_seconds}
      onExplain={explain}
    />
  );
}

export function DefocusPanel({
  seconds,
  onExplain,
  kept = "It is kept with this answer, and never lowers a Band by itself.",
}: {
  seconds: number;
  onExplain: (reason: string) => Promise<void>;
  kept?: string;
}) {
  return (
    <section
      aria-label="Time outside the Eval"
      data-testid="eval-defocus-panel"
      className="flex flex-col gap-3 rounded-md border p-4"
    >
      <h2 className="text-xl font-semibold">
        You spent {minutesAndSeconds(seconds)} outside the Eval. Why?
      </h2>
      <p>Say what you did there before you go on. {kept}</p>
      <ReasonForm onExplain={onExplain} />
    </section>
  );
}

export function DefocusSoFar({ seconds }: { seconds: number }) {
  if (seconds === 0) return null;
  return (
    <p
      className="text-sm text-muted-foreground"
      data-testid="eval-defocus"
      data-seconds={seconds}
    >
      {minutesAndSeconds(seconds)} outside the Eval during this question, kept
      with its answer.
    </p>
  );
}

function ReasonForm({
  onExplain,
}: {
  onExplain: (reason: string) => Promise<void>;
}) {
  const [reason, setReason] = useState("");
  const explaining = useMutation({ mutationFn: onExplain });
  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        explaining.mutate(reason);
      }}
    >
      <label className="flex flex-col gap-1">
        <span className="font-medium">Why you left the Eval</span>
        <textarea
          rows={3}
          className="rounded-md border p-2"
          value={reason}
          onChange={(event) => setReason(event.target.value)}
        />
      </label>
      <Button
        type="submit"
        className="self-start"
        disabled={!reason.trim() || explaining.isPending}
      >
        Back to the question
      </Button>
      {explaining.error && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(explaining.error)}
        </p>
      )}
    </form>
  );
}
