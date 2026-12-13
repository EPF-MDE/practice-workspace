import { useQuery } from "@tanstack/react-query";
import { EvalService, type GroupSessionOut } from "@/client";
import { errorMessage } from "@/packages/shared/errorMessage";
import { NoEvalPage, Notice } from "./lib/Notice";
import { FOLLOW_EVERY_MS, refusal } from "./lib/status";

export function EvalPage() {
  const session = useQuery({
    queryKey: ["eval", "session"],
    queryFn: async () => (await EvalService.studentSession()).data,
    refetchInterval: FOLLOW_EVERY_MS,
  });
  if (session.data) return <SessionNotice session={session.data} />;
  if (refusal(session.error) === "no-eval") return <NoEvalPage />;
  if (session.error)
    return (
      <Notice title="Eval">
        <p role="alert">{errorMessage(session.error)}</p>
      </Notice>
    );
  return <Notice title="Eval" />;
}

function SessionNotice({ session }: { session: GroupSessionOut }) {
  const said = {
    "not-open": `Your Group's session opens on ${session.opens_at}. This page follows it: no need to reload.`,
    open: "Your Group's session is open.",
    paused:
      "Your Group's session is paused. It resumes when the Instructor says so.",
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
