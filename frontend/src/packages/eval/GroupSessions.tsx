import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import {
  type Change,
  type InstructorGroupSessionOut,
  InstructorService,
  type SessionState,
} from "@/client";
import { SignOut } from "@/components/SignOut";
import { Button } from "@/components/ui/button";
import { errorMessage } from "@/packages/shared/errorMessage";
import { Dashboard } from "./lib/Dashboard";
import { NoEvalPage, Notice } from "./lib/Notice";
import { SoloSessionStudents } from "./lib/SoloSessionStudents";
import { FOLLOW_EVERY_MS, refusal } from "./lib/status";

const GROUPS_KEY = ["instructor", "groups"];

const STATE_IN_WORDS: Record<SessionState, string> = {
  "not-open": "Not open",
  open: "Open",
  paused: "Paused",
  closed: "Closed",
};

const CHANGE_IN_WORDS: Record<Change, string> = {
  open: "Open",
  pause: "Pause",
  resume: "Resume",
  close: "Close",
};

export function GroupSessions() {
  const groups = useQuery({
    queryKey: GROUPS_KEY,
    queryFn: async () => (await InstructorService.groupSessions()).data,
    refetchInterval: FOLLOW_EVERY_MS,
  });
  const refused = refusal(groups.error);
  if (refused === "signed-out")
    return (
      <Notice title="Group sessions">
        <a className="underline" href="/sign-in">
          Sign in with GitHub
        </a>
      </Notice>
    );
  if (refused === "not-the-instructor")
    return (
      <Notice title="Group sessions">
        <p>Only the Instructor opens the Group sessions.</p>
      </Notice>
    );
  if (refused === "no-eval") return <NoEvalPage />;
  return (
    <Notice title="Group sessions" wide>
      {groups.error && <p role="alert">{errorMessage(groups.error)}</p>}
      {groups.data && (
        <p className="text-sm text-muted-foreground">
          The break is expected after {groups.data.break_after}: pause the Group
          then, saying when it is back.
        </p>
      )}
      <ul className="flex flex-col divide-y rounded-md border">
        {groups.data?.groups.map((session) => (
          <GroupLine key={session.group} session={session} />
        ))}
      </ul>
      <SignOut />
    </Notice>
  );
}

function inAQuarterOfAnHour() {
  const later = new Date(Date.now() + 15 * 60_000);
  const [hours, minutes] = [later.getHours(), later.getMinutes()].map((n) =>
    String(n).padStart(2, "0")
  );
  return `${hours}:${minutes}`;
}

function GroupLine({ session }: { session: InstructorGroupSessionOut }) {
  return (
    <li
      className="flex flex-wrap items-center gap-4 p-4"
      aria-label={`Group ${session.group}`}
    >
      <div className="flex-1">
        <p className="font-medium">{session.group}</p>
        <p className="text-sm text-muted-foreground">
          On {session.eval_day}, when you open it
        </p>
      </div>
      <p data-testid="group-session-state">{STATE_IN_WORDS[session.state]}</p>
      {session.back_at && <p>Back at {session.back_at}</p>}
      <Changes session={session} />
      {session.without_question_set.length > 0 && (
        <output className="w-full text-sm" data-testid="without-question-set">
          Without a question set, to call to the desk:{" "}
          {session.without_question_set.join(", ")}
        </output>
      )}
      {session.without_evidence_record.length > 0 && (
        <output
          className="w-full text-sm"
          data-testid="without-evidence-record"
        >
          Without an Evidence reading record, or with its facts lost:{" "}
          {session.without_evidence_record.join(", ")}
        </output>
      )}
      <SoloSessionStudents
        group={session.group}
        students={session.students}
        groupsKey={GROUPS_KEY}
      />
      {(session.state !== "not-open" ||
        session.students.some((s) => s.solo_session === "started")) && (
        <Dashboard group={session.group} />
      )}
    </li>
  );
}

function Changes({ session }: { session: InstructorGroupSessionOut }) {
  const queryClient = useQueryClient();
  const [backAt, setBackAt] = useState(inAQuarterOfAnHour);
  const changing = useMutation({
    mutationFn: async (change: Change) =>
      (
        await InstructorService.changeGroupSession({
          path: { group: session.group, change },
          body: change === "pause" ? { back_at: backAt } : null,
        })
      ).data,
    onSettled: () => queryClient.invalidateQueries({ queryKey: GROUPS_KEY }),
  });
  return (
    <div className="flex flex-wrap items-center gap-2">
      {session.changes.includes("pause") && (
        <label className="flex items-center gap-1 text-sm">
          Back at
          <input
            type="time"
            className="rounded-md border px-2 py-1"
            value={backAt}
            onChange={(event) => setBackAt(event.target.value)}
          />
        </label>
      )}
      {session.changes.map((change) => (
        <Button
          key={change}
          size="sm"
          variant={change === "close" ? "outline" : "default"}
          disabled={changing.isPending}
          onClick={() => changing.mutate(change)}
        >
          {CHANGE_IN_WORDS[change]}
        </Button>
      ))}
      {changing.error && (
        <p role="alert" className="w-full text-sm text-destructive">
          {errorMessage(changing.error)}
        </p>
      )}
    </div>
  );
}
