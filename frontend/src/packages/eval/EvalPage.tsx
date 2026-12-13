import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { EvalService, type GroupSessionOut } from "@/client";
import { errorMessage } from "@/packages/shared/errorMessage";
import type { Draft } from "./lib/AnswerForm";
import { EvalFrame } from "./lib/EvalFrame";
import { NoEvalPage, Notice } from "./lib/Notice";
import { OpenEval } from "./lib/OpenEval";
import { OnBreak } from "./lib/Screens";
import { FOLLOW_EVERY_MS, refusal } from "./lib/status";

export function EvalPage() {
  const session = useQuery({
    queryKey: ["eval", "session"],
    queryFn: async () => (await EvalService.studentSession()).data,
    refetchInterval: FOLLOW_EVERY_MS,
  });
  if (session.data) return <Session session={session.data} />;
  if (refusal(session.error) === "no-eval") return <NoEvalPage />;
  if (session.error)
    return (
      <Notice title="Eval">
        <p role="alert">{errorMessage(session.error)}</p>
      </Notice>
    );
  return <Notice title="Eval" />;
}

function Session({ session }: { session: GroupSessionOut }) {
  const [draft, setDraft] = useState<Draft | null>(null);
  const state = (
    <p
      className="sr-only"
      data-testid="eval-session"
      data-state={session.state}
    >
      Your Group's session is {session.state.replace("-", " ")}.
    </p>
  );
  if (session.state === "open")
    return (
      <EvalFrame group={session.group}>
        {state}
        <OpenEval drafting={{ draft, onDraft: setDraft }} />
      </EvalFrame>
    );
  if (session.state === "paused")
    return (
      <EvalFrame group={session.group}>
        {state}
        <OnBreak backAt={session.back_at} />
      </EvalFrame>
    );
  const said = {
    "not-open": `Your Group's session opens on ${session.opens_at}. This page follows it: no need to reload.`,
    closed: "Your Group's session is closed.",
  }[session.state];
  return (
    <Notice title={`Eval, Group ${session.group}`}>
      <p data-testid="eval-session" data-state={session.state}>
        {said}
      </p>
    </Notice>
  );
}
