import { useQuery } from "@tanstack/react-query";
import { EvalService, type GroupSessionOut } from "@/client";
import { errorMessage } from "@/packages/shared/errorMessage";
import { useWatchAway } from "./lib/awayLog";
import { Ending } from "./lib/Ending";
import { EvalFrame } from "./lib/EvalFrame";
import { NoEvalPage, Notice } from "./lib/Notice";
import { OpenEval } from "./lib/OpenEval";
import { OnBreak } from "./lib/Screens";
import { SESSION_KEY, SoloBreak, StartSoloSession } from "./lib/SoloSession";
import { FOLLOW_EVERY_MS, refusal } from "./lib/status";

export function EvalPage({ studentId }: { studentId: number }) {
  const session = useQuery({
    queryKey: SESSION_KEY,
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

type StudentsSession = { session: GroupSessionOut; studentId: number };

function Session({ session, studentId }: StudentsSession) {
  useWatchAway(session.state === "open" || session.state === "paused");
  const solo = session.solo_session;
  const toStart = solo && !solo.started && (
    <StartSoloSession solo={solo} evalDay={session.eval_day} />
  );
  const stillToStart = toStart && !solo.day_over;
  if (
    session.state === "not-open" ||
    (session.state === "closed" && stillToStart)
  )
    return (
      <Notice title={`Eval, Group ${session.group}`}>
        <p data-testid="eval-session" data-state={session.state}>
          {session.state === "closed"
            ? "Your Group's session is closed."
            : `The Eval is on ${session.eval_day}. The Instructor opens your Group's session, and this page follows it: no need to reload.`}
        </p>
        {toStart}
      </Notice>
    );
  return (
    <EvalFrame group={session.group}>
      <p
        className="sr-only"
        data-testid="eval-session"
        data-state={session.state}
      >
        {solo?.started ? "Your Solo session" : "Your Group's session"} is{" "}
        {session.state}.
      </p>
      {toStart}
      <Started session={session} studentId={studentId} />
    </EvalFrame>
  );
}

function Started({ session, studentId }: StudentsSession) {
  const solo = session.solo_session?.started ?? false;
  if (session.state === "open")
    return <OpenEval studentId={studentId} solo={solo} />;
  if (session.state === "paused")
    return solo ? <SoloBreak /> : <OnBreak backAt={session.back_at} />;
  return (
    <Ending
      studentId={studentId}
      over={
        solo
          ? "Your Solo session is closed: the Eval's date is over."
          : "Your Group's session is closed."
      }
      solo={solo}
    />
  );
}
