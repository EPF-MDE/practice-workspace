import { useMutation, useQueryClient } from "@tanstack/react-query";
import { InstructorService } from "@/client";
import { Button } from "@/components/ui/button";
import { ErrorAlert } from "./ErrorAlert";
import { dashboardKey, studentDetailKey } from "./instructorKeys";

export function AtTheDesk({
  group,
  githubId,
  atTheDesk,
}: {
  group: string;
  githubId: number;
  atTheDesk: boolean;
}) {
  const queryClient = useQueryClient();
  const marking = useMutation({
    mutationFn: async (at: boolean) =>
      (
        await InstructorService.markAtTheDesk({
          path: { github_id: githubId },
          body: { at_the_desk: at },
        })
      ).data,
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: dashboardKey(group) }),
        queryClient.invalidateQueries({
          queryKey: studentDetailKey(group, githubId),
        }),
      ]),
  });
  const shown = marking.isPending ? marking.variables : atTheDesk;
  return (
    <div className="flex flex-col gap-1">
      <Button
        size="sm"
        variant={shown ? "default" : "outline"}
        aria-pressed={shown}
        disabled={marking.isPending}
        onClick={() => marking.mutate(!shown)}
      >
        At the desk
      </Button>
      <ErrorAlert error={marking.error} />
    </div>
  );
}
