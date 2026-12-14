import { useCallback, useRef, useState } from "react";
import { useNoPasteNorDrop } from "./clipboard";

export type Fields = { text: string; link: string };

export function FieldInputs({
  draft,
  locked,
  onChange,
  onPasteRefused,
  onLinkPasted,
}: {
  draft: Fields;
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
      <LinkField
        link={draft.link}
        locked={locked}
        onPaste={onLinkPasted}
        onChange={(link) => onChange({ ...draft, link })}
      />
    </>
  );
}

function LinkField({
  link,
  locked,
  onPaste,
  onChange,
}: {
  link: string;
  locked: boolean;
  onPaste?: () => void;
  onChange: (link: string) => void;
}) {
  return (
    <label className="flex flex-col gap-1">
      <span className="font-medium">Link (optional)</span>
      <input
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
      words. The link field below accepts a paste.
    </output>
  );
}
