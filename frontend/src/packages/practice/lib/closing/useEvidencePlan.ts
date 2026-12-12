import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import {
  type CompetencyPage,
  type ConfirmationOut,
  PracticeService,
} from "@/client";
import { evidencePanelsKey } from "@/packages/evidence/EvidencePanel";
import { useDeclarable } from "@/packages/evidence/EvidenceProject";
import {
  closingDrafts,
  type DraftScope,
  type EvidenceDraft,
  evidenceDrafts,
} from "@/packages/shared/drafts";
import { errorMessage } from "@/packages/shared/errorMessage";
import type { Levels } from "./useSelfAssessment";
import { pathKey, pathsKey } from "@/packages/shared/pathKeys";

function keptPlan(scope: DraftScope) {
  const kept = closingDrafts.getPlan(scope);
  return kept?.trim() ? kept : null;
}

function emptiness(
  text: string,
  rated: Levels["rated"],
  topLevel: Levels["topLevel"]
) {
  const levels = Object.entries(rated);
  const done = levels
    .filter(([, v]) => v.level === topLevel.id)
    .map(([point]) => point);
  const blank = text.trim() === "";
  const allDone = blank && levels.length > 0 && done.length === levels.length;
  return { allDone, doneLeftOut: blank && !allDone ? done : [] };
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
  const { allDone, doneLeftOut } = emptiness(text, rated, topLevel);
  return {
    text,
    isDraft: own === null && ownStored === null,
    own,
    draftText,
    allDone,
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

const RUNNING_REFETCH_MS = 2_000;

function useRefetchWhileRunning(scope: DraftScope, running: boolean) {
  const queryClient = useQueryClient();
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(
      () =>
        void queryClient.invalidateQueries({
          queryKey: pathKey(scope.competency),
        }),
      RUNNING_REFETCH_MS
    );
    return () => clearInterval(timer);
  }, [running, queryClient, scope.competency]);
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

function useRefused(
  {
    isError,
    error,
    reset,
  }: { isError: boolean; error: unknown; reset: () => void },
  running: boolean,
  failed: string | null
) {
  useEffect(() => {
    if (running && isError) reset();
  }, [running, isError, reset]);
  return isError ? errorMessage(error) : failed;
}

function failure({ state, message }: ConfirmationOut, confirming: boolean) {
  return confirming && state === "failed" ? message : null;
}

function changedSinceStored({ stored, own, isDraft, draftText }: Plan) {
  return (
    (own !== null && own !== (stored?.text ?? "")) ||
    (isDraft && !!stored && draftText !== stored.text)
  );
}

type SendPlanProps = {
  scope: DraftScope;
  plan: Plan;
  example: string;
  evidence: ReturnType<typeof useEvidence>;
  confirmation: ConfirmationOut;
};

export function useSendPlan({
  scope,
  plan,
  example,
  evidence: { evidence, draftEvidence },
  confirmation,
}: SendPlanProps) {
  const queryClient = useQueryClient();
  const { stored, isDraft } = plan;
  const sending = useSendOnce();
  const running = confirmation.state === "running";
  useRefetchWhileRunning(scope, running);
  const confirming = !stored?.confirmed || example.trim() !== stored.example;
  const declarable = useDeclarable(evidence);
  const declaring = !stored?.confirmed && declarable;
  const planChanged = confirming || changedSinceStored(plan);
  const held = confirming && (running || plan.doneLeftOut.length > 0);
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
    onError: () =>
      queryClient.invalidateQueries({ queryKey: pathKey(scope.competency) }),
    onSuccess: () => {
      plan.edit(null);
      if (declaring) draftEvidence(null);
      void queryClient.invalidateQueries({ queryKey: evidencePanelsKey });
      return queryClient.invalidateQueries({ queryKey: pathsKey });
    },
  });
  return {
    send,
    submit: () => sending.once(() => send.mutate()),
    confirming,
    ready: planChanged && !held,
    running,
    refused: useRefused(send, running, failure(confirmation, confirming)),
  };
}
