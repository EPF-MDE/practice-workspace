import { createFileRoute } from "@tanstack/react-router";
import { Button } from "@/components/ui/button";
import { courseQuery } from "@/course";
import { Home } from "@/packages/practice/Home";
import { dropWaitingRequests, requireStudent } from "@/session";

export const Route = createFileRoute("/")({
  beforeLoad: async ({ context }) => ({
    student: await requireStudent(context.queryClient),
    course: await context.queryClient.fetchQuery(courseQuery),
  }),
  component: HomePage,
});

function HomePage() {
  const { student, course } = Route.useRouteContext();
  return (
    <main className="mx-auto flex max-w-6xl flex-col gap-8 p-6 md:p-8">
      <header className="flex items-start justify-between gap-4">
        <div>
          <p className="text-sm text-muted-foreground">Practice workspace</p>
          <h1 className="text-3xl font-semibold" data-testid="course-name">
            {course.name}
          </h1>
          <p className="text-muted-foreground">
            {student.name}, your Group is{" "}
            <strong data-testid="group">{student.group}</strong>.
          </p>
        </div>
        <form
          method="post"
          action="/auth/logout"
          onSubmit={dropWaitingRequests}
        >
          <Button variant="outline" size="sm" type="submit">
            Sign out
          </Button>
        </form>
      </header>

      <Home studentId={student.github_id} competencies={course.competencies} />
    </main>
  );
}
