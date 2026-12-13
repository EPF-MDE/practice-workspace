import { createFileRoute } from "@tanstack/react-router";
import { EvalPage } from "@/packages/eval/EvalPage";
import { requireStudent } from "@/session";

export const Route = createFileRoute("/eval")({
  beforeLoad: async ({ context }) => ({
    student: await requireStudent(context.queryClient),
  }),
  component: StudentEval,
});

function StudentEval() {
  const { student } = Route.useRouteContext();
  return <EvalPage studentId={student.github_id} />;
}
