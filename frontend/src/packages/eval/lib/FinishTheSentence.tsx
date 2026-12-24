import { useEffect, useRef } from "react";
import type { AnsweredOut } from "@/client";
import { Button } from "@/components/ui/button";
import { ErrorAlert } from "./ErrorAlert";
import { SentAnswer } from "./SentAnswer";
import { useSendCanDo } from "./useEnding";

const LONGEST_SENTENCE = 300;

export function FinishTheSentence({
  chosen,
  studentId,
  iCan,
  onChange,
  onChooseAnother,
}: {
  chosen: AnsweredOut;
  studentId: number;
  iCan: string;
  onChange: (iCan: string) => void;
  onChooseAnother: () => void;
}) {
  const sending = useSendCanDo(studentId);
  return (
    <form
      data-testid="eval-sentence"
      className="flex flex-col gap-6"
      onSubmit={(event) => {
        event.preventDefault();
        sending.mutate({ number: chosen.number, i_can: iCan });
      }}
    >
      <h2 className="text-2xl font-semibold text-balance">
        Finish this sentence in your own words
      </h2>
      <Sentence iCan={iCan} locked={sending.isPending} onChange={onChange} />
      <div className="flex flex-col gap-2">
        <p className="text-sm text-muted-foreground">Your proof</p>
        <SentAnswer sent={chosen.sent} />
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" disabled={!iCan.trim() || sending.isPending}>
          Send my sentence
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={sending.isPending}
          onClick={onChooseAnother}
        >
          Choose another answer
        </Button>
        <p className="text-sm text-muted-foreground">You send it once.</p>
      </div>
      <ErrorAlert error={sending.error} />
    </form>
  );
}

function Sentence({
  iCan,
  locked,
  onChange,
}: {
  iCan: string;
  locked: boolean;
  onChange: (iCan: string) => void;
}) {
  const field = useRef<HTMLTextAreaElement>(null);
  useEffect(() => field.current?.focus(), []);
  return (
    <label className="flex flex-col gap-2">
      <span className="text-xl font-medium">I can</span>
      <textarea
        ref={field}
        rows={3}
        maxLength={LONGEST_SENTENCE}
        spellCheck
        className="rounded-md border p-2 text-xl"
        value={iCan}
        disabled={locked}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}
