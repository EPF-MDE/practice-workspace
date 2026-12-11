import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import { type CompetencyPage, PracticeService } from "@/client";
import { evidencePanelsKey } from "@/packages/evidence/EvidencePanel";
import { useDeclarable } from "@/packages/evidence/EvidenceProject";
import {
  closingDrafts,
  type DraftScope,
  type EvidenceDraft,
  evidenceDrafts,
} from "@/packages/shared/drafts";
import type { Levels } from "./useSelfAssessment";
import { pathKey, pathsKey } from "@/packages/shared/pathKeys";

function keptPlan(scope: DraftScope) {
  const kept = closingDrafts.getPlan(scope);
  return kept?.trim() ? kept : null;
}

export function usePlan(
  scope: DraftScope,
  page: CompetencyPage,
  { rated, topLevel }: Pick<Levels, "rated" | "topLevel">
) {
  const { competency } = scope;
  const forDraft = Object.fromEntries(
    Object.entries(rated).filter(([, v]) => v.level !== topLevel.id)
  );
  const draft = useQuery({
    queryKey: [...pathKey(competency), "draft", forDraft],
    queryFn: async () =>
      (
        await PracticeService.draftEvidencePlan({
          path: { competency },
          body: { levels: forDraft },
        })
      ).data,
    placeholderData: (previous) => previous,
  });
  const draftText = draft.data?.text ?? page.evidence_plan_draft;
  const [own, setOwn] = useState<string | null>(() => keptPlan(scope));
  const stored = page.evidence_plan;
  const ownStored = stored && !stored.drafted ? stored.text : null;
  const edit = (text: string | null) => {
    setOwn(text);
    closingDrafts.setPlan(scope, text);
  };
  const text = own ?? ownStored ?? draftText;
  const doneLeftOut =
    text.trim() === ""
      ? Object.entries(rated)
          .filter(([, v]) => v.level === topLevel.id)
          .map(([point]) => point)
      : [];
  return {
    text,
    isDraft: own === null && ownStored === null,
    own,
    draftText,
    doneLeftOut,
    topLevel,
    stored,
    edit,
  };
}

export type Plan = ReturnType<typeof usePlan>;

export function useExample(scope: DraftScope, stored: Plan["stored"]) {
  const [example, setExample] = useState(
    () => closingDrafts.getExample(scope) ?? stored?.example ?? ""
  );
  const type = (text: string) => {
    setExample(text);
    closingDrafts.setExample(scope, text);
  };
  return { example, type };
}

export function useEvidence(scope: DraftScope) {
  const [evidence, setEvidence] = useState<EvidenceDraft>(
    () => evidenceDrafts.get(scope) ?? { url: "", what_to_read: "" }
  );
  const draftEvidence = (next: EvidenceDraft | null) => {
    setEvidence(next ?? { url: "", what_to_read: "" });
    evidenceDrafts.set(scope, next);
  };
  return { evidence, draftEvidence };
}

async function sendPlan({
  competency,
  confirming,
  ...body
}: {
  competency: string;
  confirming: boolean;
  text: string;
  example: string;
  declaration: EvidenceDraft | null;
  drafted: boolean;
}) {
  if (confirming)
    return (
      await PracticeService.closeCompetency({ path: { competency }, body })
    ).data;
  return (
    await PracticeService.sendEvidencePlan({
      path: { competency },
      body: { text: body.text, drafted: body.drafted },
    })
  ).data;
}

const CONFIRMATION_REFETCH_MS = 2_000;

function useConfirmationOnServer(
  competency: string,
  confirmation: CompetencyPage["confirmation"]
) {
  const queryClient = useQueryClient();
  const running = confirmation?.state === "running";
  const refetch = useCallback(
    () =>
      queryClient.invalidateQueries({
        queryKey: pathKey(competency),
        exact: true,
      }),
    [queryClient, competency]
  );
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(() => void refetch(), CONFIRMATION_REFETCH_MS);
    return () => clearInterval(timer);
  }, [running, refetch]);
  return {
    running,
    failure:
      confirmation?.state === "failed" ? (confirmation.message ?? null) : null,
    refetch,
  };
}

function useErrorGivesWayToRunning(
  running: boolean,
  { isError, reset }: { isError: boolean; reset: () => void }
) {
  useEffect(() => {
    if (running && isError) reset();
  }, [running, isError, reset]);
}

function useSendOnce() {
  const inFlight = useRef(false);
  return {
    end: () => {
      inFlight.current = false;
    },
    once: (send: () => void) => {
      if (inFlight.current) return;
      inFlight.current = true;
      send();
    },
  };
}

function changedSinceStored({ stored, own, isDraft, draftText }: Plan) {
  return (
    (own !== null && own !== (stored?.text ?? "")) ||
    (isDraft && !!stored && draftText !== stored.text)
  );
}

export function useSendPlan({
  scope,
  plan,
  example,
  evidence: { evidence, draftEvidence },
  confirmation,
}: {
  scope: DraftScope;
  plan: Plan;
  example: string;
  evidence: ReturnType<typeof useEvidence>;
  confirmation: CompetencyPage["confirmation"];
}) {
  const queryClient = useQueryClient();
  const { stored, isDraft } = plan;
  const sending = useSendOnce();
  const onServer = useConfirmationOnServer(scope.competency, confirmation);
  const confirming = !stored?.confirmed || example.trim() !== stored.example;
  const declarable = useDeclarable(evidence);
  const declaring = !stored?.confirmed && declarable;
  const planChanged = confirming || changedSinceStored(plan);
  const held = confirming && (onServer.running || plan.doneLeftOut.length > 0);
  const send = useMutation({
    mutationFn: () =>
      sendPlan({
        competency: scope.competency,
        confirming,
        text: plan.text,
        example,
        declaration: declaring ? evidence : null,
        drafted: isDraft,
      }),
    onSettled: sending.end,
    onError: onServer.refetch,
    onSuccess: () => {
      plan.edit(null);
      if (declaring) draftEvidence(null);
      void queryClient.invalidateQueries({ queryKey: evidencePanelsKey });
      return queryClient.invalidateQueries({ queryKey: pathsKey });
    },
  });
  useErrorGivesWayToRunning(onServer.running, send);
  return {
    send,
    submit: () => sending.once(() => send.mutate()),
    confirming,
    ready: planChanged && !held,
    onServer,
  };
}
