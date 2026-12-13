import { createFileRoute } from "@tanstack/react-router";
import { GroupSessions } from "@/packages/eval/GroupSessions";

export const Route = createFileRoute("/instructor")({
  component: GroupSessions,
});
