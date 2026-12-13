import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  type Change,
  type GroupSessionOut,
  InstructorService,
  type SessionState,
} from "@/client";
import { SignOut } from "@/components/SignOut";
import { Button } from "@/components/ui/button";
import { errorMessage } from "@/packages/shared/errorMessage";
import { NoEvalPage, Notice } from "./lib/Notice";
import { FOLLOW_EVERY_MS, refusal } from "./lib/status";

const GROUPS_KEY = ["instructor", "groups"];

const STATE_IN_WORDS: Record<SessionState, string> = {
  "not-open": "Not open",
  open: "Open",
  paused: "Paused",
  closed: "Closed",
};

const CHANGES_FROM: Record<SessionState, Change[]> = {
  "not-open": ["open"],
  open: ["pause", "close"],
  paused: ["resume", "close"],
  closed: [],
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
    <Notice title="Group sessions">
      {groups.error && <p role="alert">{errorMessage(groups.error)}</p>}
      <ul className="flex flex-col divide-y rounded-md border">
        {groups.data?.groups.map((session) => (
          <GroupLine key={session.group} session={session} />
        ))}
      </ul>
      <SignOut />
    </Notice>
  );
}

function GroupLine({ session }: { session: GroupSessionOut }) {
  const queryClient = useQueryClient();
  const changing = useMutation({
    mutationFn: async (change: Change) =>
      (
        await InstructorService.changeGroupSession({
          path: { group: session.group, change },
        })
      ).data,
    onSettled: () => queryClient.invalidateQueries({ queryKey: GROUPS_KEY }),
  });
  return (
    <li
      className="flex flex-wrap items-center gap-4 p-4"
      aria-label={`Group ${session.group}`}
    >
      <div className="flex-1">
        <p className="font-medium">{session.group}</p>
        <p className="text-sm text-muted-foreground">
          Opens on {session.opens_at}
        </p>
      </div>
      <p data-testid="group-session-state">{STATE_IN_WORDS[session.state]}</p>
      <div className="flex gap-2">
        {CHANGES_FROM[session.state].map((change) => (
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
      </div>
      {changing.error && (
        <p role="alert" className="w-full text-sm text-destructive">
          {errorMessage(changing.error)}
        </p>
      )}
    </li>
  );
}
