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
  version: number;
  number: number;
  asked: Asked;
  kept: DraftOut | null | undefined;
};

export function useDraft({ studentId, version, number, asked, kept }: DraftOf) {
  const question = `${version}:${questionKey({ number, asked })}`;
  const [draft, setDraft] = useState<EvalDraft>(
    () => evalDrafts.get(studentId, question) ?? kept ?? EMPTY
  );
  const [saved, setSaved] = useState<EvalDraft | null | undefined>(kept);
  const [failures, setFailures] = useState(0);

  useEffect(() => {
    if (same(draft, saved)) return;
    const timer = setTimeout(() => {
      EvalService.saveDraft({
        body: { number, follow_up: isFollowUp(asked), ...draft },
      }).then(
        () => setSaved(draft),
        () => setFailures((count) => count + 1)
      );
    }, SAVE_AFTER_MS);
    return () => clearTimeout(timer);
  }, [draft, saved, failures, number, asked]);

  const change = (fields: EvalDraft) => {
    evalDrafts.set(studentId, question, fields);
    setDraft(fields);
  };
  const forget = () => evalDrafts.forget(studentId, question);
  return { draft, change, forget };
}
