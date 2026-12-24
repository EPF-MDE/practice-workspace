import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { useNoPasteNorDrop } from "./clipboard";

export type Fields = { text: string; link: string };

export function FieldInputs({
  draft,
  callsForALink,
  locked,
  onChange,
  onPasteRefused,
  onLinkPasted,
}: {
  draft: Fields;
  callsForALink: boolean;
  locked: boolean;
  onChange: (fields: Fields) => void;
  onPasteRefused?: () => void;
  onLinkPasted?: () => void;
}) {
  const textField = useRef<HTMLTextAreaElement>(null);
  const [refused, setRefused] = useState(false);
  useNoPasteNorDrop(
    textField,
    useCallback(() => {
      setRefused(true);
      onPasteRefused?.();
    }, [onPasteRefused])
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
      {refused && <PasteRefused />}
      <OptionalLink
        link={draft.link}
        callsForALink={callsForALink}
        locked={locked}
        onPaste={onLinkPasted}
        onChange={(link) => onChange({ ...draft, link })}
      />
    </>
  );
}

type LinkProps = {
  link: string;
  locked: boolean;
  onPaste?: () => void;
  onChange: (link: string) => void;
};

function OptionalLink({
  callsForALink,
  ...field
}: LinkProps & { callsForALink: boolean }) {
  const [shown, setShown] = useState<"hidden" | "shown" | "added">(
    callsForALink || field.link !== "" ? "shown" : "hidden"
  );
  if (shown === "hidden")
    return (
      <Button
        type="button"
        variant="ghost"
        size="sm"
        className="self-start px-0 text-muted-foreground"
        disabled={field.locked}
        onClick={() => setShown("added")}
      >
        Add a link
      </Button>
    );
  return <LinkField {...field} justAdded={shown === "added"} />;
}

function LinkField({
  link,
  locked,
  justAdded,
  onPaste,
  onChange,
}: LinkProps & { justAdded: boolean }) {
  const field = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (justAdded) field.current?.focus();
  }, [justAdded]);
  return (
    <label className="flex flex-col gap-1">
      <span className="font-medium">Link (optional)</span>
      <input
        ref={field}
        type="text"
        inputMode="url"
        placeholder="https://"
        className="rounded-md border p-2"
        value={link}
        disabled={locked}
        onPaste={onPaste}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}

function PasteRefused() {
  return (
    <output data-testid="eval-paste-refused" className="text-sm">
      Pasting and dropping text are blocked in your answer: type it in your own
      words. A link can be pasted in its own field.
    </output>
  );
}
