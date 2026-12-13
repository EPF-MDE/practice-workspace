import { useEffect, useState } from "react";
import { type Asked, type DraftOut, EvalService } from "@/client";
import { type EvalDraft, evalDrafts } from "@/packages/shared/drafts";
import { isFollowUp, questionKey } from "./asked";

const SAVE_AFTER_MS = 1_000;
const EMPTY: EvalDraft = { text: "", link: "" };

function same(a: EvalDraft, b: EvalDraft | null | undefined) {
  return a.text === (b?.text ?? "") && a.link === (b?.link ?? "");
}

export type DraftOf = {
  studentId: number;
  number: number;
  asked: Asked;
  kept: DraftOut | null | undefined;
};

export function useDraft({ studentId, number, asked, kept }: DraftOf) {
  const question = questionKey({ number, asked });
  const [draft, setDraft] = useState<EvalDraft>(
    () => evalDrafts.get(studentId, question) ?? kept ?? EMPTY
  );
  const [unsaved, setUnsaved] = useState(() => !same(draft, kept));

  useEffect(() => {
    if (!unsaved) return;
    const timer = setTimeout(() => {
      EvalService.saveDraft({
        body: { number, follow_up: isFollowUp(asked), ...draft },
      }).then(
        () => setUnsaved(false),
        () => undefined
      );
    }, SAVE_AFTER_MS);
    return () => clearTimeout(timer);
  }, [draft, unsaved, number, asked]);

  const change = (fields: EvalDraft) => {
    evalDrafts.set(studentId, question, fields);
    setDraft(fields);
    setUnsaved(true);
  };
  const forget = () => evalDrafts.forget(studentId, question);
  return { draft, change, forget };
}
