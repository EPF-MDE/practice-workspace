import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { EvalService, type EvalScreenOut } from "@/client";
import { Button } from "@/components/ui/button";
import { isFollowUp } from "./asked";
import { FieldInputs } from "./AnswerFields";
import { ErrorAlert } from "./ErrorAlert";
import { type DraftOf, useDraft } from "./useDraft";

type Answer = { text: string; link: string; dont_know: boolean };

function useSending(
  { number, asked }: DraftOf,
  onSent: (next: EvalScreenOut) => void
) {
  return useMutation({
    mutationFn: async (answer: Answer) =>
      (
        await EvalService.sendEvalAnswer({
          body: {
            number,
            follow_up: isFollowUp(asked),
            text: answer.dont_know ? "" : answer.text,
            link: answer.dont_know || !answer.link.trim() ? null : answer.link,
            dont_know: answer.dont_know,
          },
        })
      ).data,
    onSuccess: onSent,
  });
}

export function AnswerForm({
  question,
  callsForALink,
  onSent,
}: {
  question: DraftOf;
  callsForALink: boolean;
  onSent: (next: EvalScreenOut) => void;
}) {
  const { draft, change, forget } = useDraft(question);
  const [confirming, setConfirming] = useState<Answer | null>(null);
  const sending = useSending(question, (next) => {
    forget();
    onSent(next);
  });
  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        setConfirming({ text: draft.text, link: draft.link, dont_know: false });
      }}
    >
      <FieldInputs
        draft={draft}
        callsForALink={callsForALink}
        locked={confirming !== null}
        onChange={change}
      />
      {confirming ? (
        <Confirm
          answer={confirming}
          pending={sending.isPending}
          onSend={() =>
            sending.mutate(confirming, { onSettled: () => setConfirming(null) })
          }
          onBack={() => setConfirming(null)}
        />
      ) : (
        <SendButtons
          canSend={draft.text.trim() !== ""}
          onDontKnow={() =>
            setConfirming({ text: "", link: "", dont_know: true })
          }
        />
      )}
      <ErrorAlert error={sending.error} />
    </form>
  );
}

function SendButtons({
  canSend,
  onDontKnow,
}: {
  canSend: boolean;
  onDontKnow: () => void;
}) {
  return (
    <div className="flex gap-3">
      <Button type="submit" disabled={!canSend}>
        Send
      </Button>
      <Button type="button" variant="outline" onClick={onDontKnow}>
        I don't know
      </Button>
    </div>
  );
}

function Confirm({
  answer,
  pending,
  onSend,
  onBack,
}: {
  answer: Answer;
  pending: boolean;
  onSend: () => void;
  onBack: () => void;
}) {
  return (
    <div
      role="alertdialog"
      aria-label="Send this answer?"
      className="flex flex-col gap-3 rounded-md border p-4"
    >
      <p>
        {answer.dont_know
          ? 'Send "I don\'t know" for this question?'
          : "Send this answer?"}{" "}
        An answer sent cannot be reopened.
      </p>
      <div className="flex gap-3">
        <Button type="button" disabled={pending} onClick={onSend}>
          Yes, send it
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={pending}
          onClick={onBack}
        >
          Back to my answer
        </Button>
      </div>
    </div>
  );
}
