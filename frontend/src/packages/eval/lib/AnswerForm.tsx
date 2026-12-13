import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { type Asked, EvalService, type EvalScreenOut } from "@/client";
import { Button } from "@/components/ui/button";
import { errorMessage } from "@/packages/shared/errorMessage";

type Answer = { text: string; link: string; dont_know: boolean };
type Fields = Omit<Answer, "dont_know">;
export type Draft = Fields & { number: number; asked: Asked };
export type Drafting = {
  draft: Draft | null;
  onDraft: (draft: Draft) => void;
};

function useSending(
  number: number,
  asked: Asked,
  onSent: (next: EvalScreenOut) => void
) {
  return useMutation({
    mutationFn: async (answer: Answer) =>
      (
        await EvalService.sendEvalAnswer({
          body: {
            number,
            follow_up: asked === "follow-up",
            text: answer.dont_know ? "" : answer.text,
            link: answer.dont_know || !answer.link.trim() ? null : answer.link,
            dont_know: answer.dont_know,
          },
        })
      ).data,
    onSuccess: onSent,
  });
}

function draftOf(kept: Draft | null, number: number, asked: Asked): Draft {
  return kept?.number === number && kept.asked === asked
    ? kept
    : { number, asked, text: "", link: "" };
}

export function AnswerForm({
  number,
  asked,
  drafting: { draft: kept, onDraft },
  onSent,
}: {
  number: number;
  asked: Asked;
  drafting: Drafting;
  onSent: (next: EvalScreenOut) => void;
}) {
  const draft = draftOf(kept, number, asked);
  const [confirming, setConfirming] = useState<Answer | null>(null);
  const sending = useSending(number, asked, onSent);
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
        locked={confirming !== null}
        onChange={(fields) => onDraft({ ...fields, number, asked })}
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
      <SendError error={sending.error} />
    </form>
  );
}

function SendError({ error }: { error: Error | null }) {
  if (!error) return null;
  return (
    <p role="alert" className="text-sm text-destructive">
      {errorMessage(error)}
    </p>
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

function FieldInputs({
  draft,
  locked,
  onChange,
}: {
  draft: Fields;
  locked: boolean;
  onChange: (fields: Fields) => void;
}) {
  return (
    <>
      <label className="flex flex-col gap-1">
        <span className="font-medium">Your answer</span>
        <textarea
          rows={10}
          className="rounded-md border p-2"
          value={draft.text}
          disabled={locked}
          onChange={(event) => onChange({ ...draft, text: event.target.value })}
        />
      </label>
      <label className="flex flex-col gap-1">
        <span className="font-medium">Link (optional)</span>
        <input
          type="text"
          inputMode="url"
          placeholder="https://"
          className="rounded-md border p-2"
          value={draft.link}
          disabled={locked}
          onChange={(event) => onChange({ ...draft, link: event.target.value })}
        />
      </label>
    </>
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
