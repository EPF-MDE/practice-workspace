import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  type GroupStudentOut,
  InstructorService,
  type SoloStanding,
} from "@/client";
import { Button } from "@/components/ui/button";
import { ErrorAlert } from "./ErrorAlert";

const STANDING_IN_WORDS: Record<SoloStanding, string> = {
  "not-allowed": "",
  allowed: "Allowed, not started",
  started: "Started",
};

export function SoloSessionStudents({
  group,
  students,
  groupsKey,
}: {
  group: string;
  students: GroupStudentOut[];
  groupsKey: string[];
}) {
  const allowed = students.filter((s) => s.solo_session !== "not-allowed");
  return (
    <details className="w-full text-sm" data-testid="solo-sessions">
      <summary className="cursor-pointer">
        Solo sessions ({allowed.length} allowed)
      </summary>
      <p className="py-2 text-muted-foreground">
        A Student who cannot sit the Eval with Group {group} starts it
        themselves, on the Eval's date, at the time they want.
      </p>
      <ul className="flex flex-col divide-y">
        {students.map((student) => (
          <StudentLine
            key={student.github_id}
            student={student}
            groupsKey={groupsKey}
          />
        ))}
      </ul>
    </details>
  );
}

function StudentLine({
  student,
  groupsKey,
}: {
  student: GroupStudentOut;
  groupsKey: string[];
}) {
  const queryClient = useQueryClient();
  const allowing = useMutation({
    mutationFn: async () =>
      (
        await InstructorService.allowSoloSession({
          path: { github_id: student.github_id },
        })
      ).data,
    onSettled: () => queryClient.invalidateQueries({ queryKey: groupsKey }),
  });
  return (
    <li
      className="flex flex-wrap items-center gap-2 py-1"
      aria-label={student.name}
      data-solo-session={student.solo_session}
    >
      <span className="flex-1">{student.name}</span>
      {student.solo_session === "not-allowed" ? (
        <Button
          size="sm"
          variant="outline"
          disabled={allowing.isPending}
          onClick={() => allowing.mutate()}
        >
          Allow a Solo session
        </Button>
      ) : (
        <span>{STANDING_IN_WORDS[student.solo_session]}</span>
      )}
      <ErrorAlert error={allowing.error} />
    </li>
  );
}
