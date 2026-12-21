import { useQuery } from "@tanstack/react-query";
import { EvalService, type GroupSessionOut } from "@/client";
import { errorMessage } from "@/packages/shared/errorMessage";
import { useWatchAway } from "./lib/awayLog";
import { EvalFrame } from "./lib/EvalFrame";
import { NoEvalPage, Notice } from "./lib/Notice";
import { OpenEval } from "./lib/OpenEval";
import { OnBreak } from "./lib/Screens";
import { FOLLOW_EVERY_MS, refusal } from "./lib/status";

export function EvalPage({ studentId }: { studentId: number }) {
  const session = useQuery({
    queryKey: ["eval", "session"],
    queryFn: async () => (await EvalService.studentSession()).data,
    refetchInterval: FOLLOW_EVERY_MS,
  });
  if (session.data)
    return <Session session={session.data} studentId={studentId} />;
  if (refusal(session.error) === "no-eval") return <NoEvalPage />;
  if (session.error)
    return (
      <Notice title="Eval">
        <p role="alert">{errorMessage(session.error)}</p>
      </Notice>
    );
  return <Notice title="Eval" />;
}

function Session({
  session,
  studentId,
}: {
  session: GroupSessionOut;
  studentId: number;
}) {
  useWatchAway(session.state === "open" || session.state === "paused");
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
        <OpenEval studentId={studentId} />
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
    "not-open": `The Eval is on ${session.eval_day}. The Instructor opens your Group's session, and this page follows it: no need to reload.`,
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
