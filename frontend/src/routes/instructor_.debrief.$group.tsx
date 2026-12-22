import { createFileRoute } from "@tanstack/react-router";
import { DebriefView } from "@/packages/eval/DebriefView";

export const Route = createFileRoute("/instructor_/debrief/$group")({
  component: DebriefRoute,
});

function DebriefRoute() {
  const { group } = Route.useParams();
  return <DebriefView group={group} />;
}
