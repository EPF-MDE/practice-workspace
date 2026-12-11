import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { errorMessage } from "@/packages/shared/errorMessage";
import type { Plan, useExample, useSendPlan } from "./useEvidencePlan";

export function PlanEditor({ plan, over }: { plan: Plan; over: boolean }) {
  return (
    <>
      <h3 className="text-xl font-semibold">Your Evidence Plan</h3>
      {plan.doneLeftOut.length > 0 ? (
        <p className="text-sm" data-testid="plan-empty">
          Your Evidence Plan is empty. Its draft never lists the points at the
          top level, “{plan.topLevel.label}”, and the Repository reading does
          not look for them. For each of them, write here where it shows in your
          repository: {plan.doneLeftOut.join(", ")}.
        </p>
      ) : (
        <p className="text-sm text-muted-foreground">
          {plan.isDraft
            ? "It drafts itself as you rate. Rewrite, move, remove or add lines as you like: once you edit it, your text wins."
            : "Your own text. Removing a line leaves your levels as they are."}
        </p>
      )}
      <textarea
        aria-label="Your Evidence Plan"
        rows={14}
        className={cn(
          "rounded-md border p-2 font-mono text-sm",
          plan.isDraft && "text-muted-foreground"
        )}
        value={plan.text}
        placeholder={
          plan.doneLeftOut.length > 0
            ? `${plan.doneLeftOut[0]}: where it shows in your repository`
            : undefined
        }
        disabled={over}
        onChange={(event) => plan.edit(event.target.value)}
      />
      {!plan.isDraft && (
        <div>
          <Button
            size="sm"
            variant="outline"
            disabled={over}
            onClick={() => plan.edit(plan.draftText)}
          >
            Start again from my levels
          </Button>
        </div>
      )}
    </>
  );
}

export function ExampleField({
  example: { example, type },
  over,
}: {
  example: ReturnType<typeof useExample>;
  over: boolean;
}) {
  return (
    <label className="flex flex-col gap-1">
      <span className="font-semibold">
        One example you will show at the Eval
      </span>
      <textarea
        name="example"
        rows={3}
        className="rounded-md border p-2"
        value={example}
        disabled={over}
        onChange={(event) => type(event.target.value)}
      />
    </label>
  );
}

function sendLabel(confirming: boolean, isDraft: boolean) {
  if (confirming) return "Confirm my Evidence Plan";
  return isDraft ? "Send the updated draft" : "Send my edited plan";
}

function ConfirmingStatus({
  pending,
  runningOnServer,
  doneLeftOut,
}: {
  pending: boolean;
  runningOnServer: boolean;
  doneLeftOut: string[];
}) {
  if (doneLeftOut.length > 0)
    return (
      <span className="text-sm text-muted-foreground">
        Write in your Evidence Plan where your points at the top level show,
        then confirm it.
      </span>
    );
  if (pending)
    return (
      <output className="text-sm text-muted-foreground">
        Confirming… this can take a minute. Keep this page open.
      </output>
    );
  if (!runningOnServer) return null;
  return (
    <output className="text-sm text-muted-foreground">
      Your Evidence Plan is being confirmed, from another tab or from this page
      before it reloaded: this page shows it once stored.
    </output>
  );
}

function SendFailure({
  send,
  confirming,
  onServer,
}: Pick<ReturnType<typeof useSendPlan>, "send" | "confirming" | "onServer">) {
  const failure = send.isError
    ? errorMessage(send.error)
    : confirming && !send.isPending
      ? onServer.failure
      : null;
  if (!failure) return null;
  return (
    <span role="alert" className="text-sm text-destructive">
      {failure}
    </span>
  );
}

export function PlanSendBar({
  plan: { stored, isDraft, doneLeftOut },
  example,
  over,
  sending: { send, submit, confirming, ready, onServer },
}: {
  plan: Plan;
  example: string;
  over: boolean;
  sending: ReturnType<typeof useSendPlan>;
}) {
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Button
        disabled={over || send.isPending || !ready || !example.trim()}
        onClick={submit}
      >
        {sendLabel(confirming, isDraft)}
      </Button>
      {confirming && (
        <ConfirmingStatus
          pending={send.isPending}
          runningOnServer={onServer.running}
          doneLeftOut={doneLeftOut}
        />
      )}
      {stored && (
        <span className="text-sm text-muted-foreground" data-testid="plan-sent">
          Version {stored.version} {stored.confirmed ? "confirmed" : "sent"}{" "}
          {new Date(stored.sent_at).toLocaleString()}.
        </span>
      )}
      <SendFailure send={send} confirming={confirming} onServer={onServer} />
    </div>
  );
}
