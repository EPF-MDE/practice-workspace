import { useMutation } from "@tanstack/react-query";
import { useCallback, useRef, useState } from "react";
import { EvalService, type EvalScreenOut } from "@/client";
import { Button } from "@/components/ui/button";
import { isFollowUp } from "./asked";
import { useNoPasteNorDrop } from "./clipboard";
import { ErrorAlert } from "./ErrorAlert";
import { type DraftOf, useDraft } from "./useDraft";

type Answer = { text: string; link: string; dont_know: boolean };
type Fields = Omit<Answer, "dont_know">;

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
  onSent,
}: {
  question: DraftOf;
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

function FieldInputs({
  draft,
  locked,
  onChange,
}: {
  draft: Fields;
  locked: boolean;
  onChange: (fields: Fields) => void;
}) {
  const textField = useRef<HTMLTextAreaElement>(null);
  const [refused, setRefused] = useState(false);
  useNoPasteNorDrop(
    textField,
    useCallback(() => setRefused(true), [])
  );
  return (
    <>
      <label className="flex flex-col gap-1">
        <span className="font-medium">Your answer</span>
        <textarea
          ref={textField}
          rows={10}
          spellCheck
          className="rounded-md border p-2"
          value={draft.text}
          disabled={locked}
          onChange={(event) => onChange({ ...draft, text: event.target.value })}
        />
      </label>
      {refused && (
        <output data-testid="eval-paste-refused" className="text-sm">
          Pasting and dropping text are blocked in your answer: type it in your
          own words. The link field below accepts a paste.
        </output>
      )}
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
