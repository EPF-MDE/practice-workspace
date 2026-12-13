import { type RefObject, useEffect, useState } from "react";

const TOAST_FOR_MS = 4_000;
const BLOCKED_INPUT = new Set(["insertFromPaste", "insertFromDrop"]);

export function useNoPasteNorDrop(
  field: RefObject<HTMLElement | null>,
  onRefused: () => void
) {
  useEffect(() => {
    const element = field.current;
    if (!element) return;
    const refuse = (event: Event) => {
      event.preventDefault();
      onRefused();
    };
    const refuseInput = (event: Event) => {
      if (event instanceof InputEvent && BLOCKED_INPUT.has(event.inputType))
        refuse(event);
    };
    element.addEventListener("paste", refuse);
    element.addEventListener("drop", refuse);
    element.addEventListener("beforeinput", refuseInput);
    return () => {
      element.removeEventListener("paste", refuse);
      element.removeEventListener("drop", refuse);
      element.removeEventListener("beforeinput", refuseInput);
    };
  }, [field, onRefused]);
}

export function useCopyToast() {
  const [shown, setShown] = useState(0);
  useEffect(() => {
    if (shown === 0) return;
    const timer = setTimeout(() => setShown(0), TOAST_FOR_MS);
    return () => clearTimeout(timer);
  }, [shown]);
  const toast = shown ? (
    <output
      data-testid="eval-copy-toast"
      className="fixed right-4 bottom-4 rounded-md border bg-background p-3 text-sm shadow"
    >
      You could still take a screenshot, but what's the point?
    </output>
  ) : null;
  return { onCopy: () => setShown(Date.now()), toast };
}
