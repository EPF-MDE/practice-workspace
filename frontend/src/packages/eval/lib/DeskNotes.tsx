import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { type DeskNoteOut, InstructorService } from "@/client";
import { Button } from "@/components/ui/button";
import { ErrorAlert } from "./ErrorAlert";
import { dashboardKey, studentDetailKey } from "./instructorKeys";

type OnAnAnswer = {
  group: string;
  githubId: number;
  question: number;
  followUp: boolean;
};

export function DeskNotes({
  notes,
  toAsk,
  formOpen,
  ...answer
}: OnAnAnswer & { notes: DeskNoteOut[]; toAsk: string; formOpen: boolean }) {
  return (
    <div
      className="flex flex-col gap-2 text-sm"
      data-testid="detail-desk-notes"
    >
      {notes.length > 0 && (
        <ul className="flex flex-col gap-1">
          {notes.map((note) => (
            <li
              key={`${note.at}-${note.asked}-${note.settled_by}`}
              className="rounded-md bg-muted p-2"
              data-testid="desk-note"
            >
              <p>
                <span className="font-medium">Asked: </span>
                {note.asked}
              </p>
              <p>
                <span className="font-medium">Settled by: </span>
                {note.settled_by}
              </p>
            </li>
          ))}
        </ul>
      )}
      <details open={formOpen}>
        <summary className="cursor-pointer font-medium">
          {notes.length > 0 ? "Add another desk note" : "Add a desk note"}
        </summary>
        <DeskNoteForm
          key={`${answer.githubId}-${answer.question}-${answer.followUp}`}
          {...answer}
          toAsk={toAsk}
        />
      </details>
    </div>
  );
}

function useSaveDeskNote(
  { group, githubId, question, followUp }: OnAnAnswer,
  saved: () => void
) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (note: { asked: string; settled_by: string }) =>
      (
        await InstructorService.saveDeskNote({
          path: { group, github_id: githubId },
          body: { question, follow_up: followUp, ...note },
        })
      ).data,
    onSuccess: (detail) => {
      queryClient.setQueryData(studentDetailKey(group, githubId), detail);
      saved();
      return queryClient.invalidateQueries({ queryKey: dashboardKey(group) });
    },
  });
}

function DeskNoteForm({ toAsk, ...answer }: OnAnAnswer & { toAsk: string }) {
  const [asked, setAsked] = useState(toAsk);
  const [settledBy, setSettledBy] = useState("");
  const saving = useSaveDeskNote(answer, () => {
    setAsked("");
    setSettledBy("");
  });
  const what = answer.followUp ? "the follow-up's answer" : "this answer";
  return (
    <form
      className="flex flex-col gap-2 pt-2"
      aria-label={`Desk note on ${what}`}
      onSubmit={(event) => {
        event.preventDefault();
        saving.mutate({ asked, settled_by: settledBy });
      }}
    >
      <NoteField
        label="What you asked at the desk"
        value={asked}
        onChange={setAsked}
      />
      <NoteField
        label="What settled it"
        value={settledBy}
        onChange={setSettledBy}
      />
      <div>
        <Button
          size="sm"
          type="submit"
          disabled={saving.isPending || !asked.trim() || !settledBy.trim()}
        >
          Save the desk note
        </Button>
      </div>
      <ErrorAlert error={saving.error} />
    </form>
  );
}

function NoteField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="flex flex-col gap-1">
      {label}
      <textarea
        className="rounded-md border p-2"
        rows={2}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}
