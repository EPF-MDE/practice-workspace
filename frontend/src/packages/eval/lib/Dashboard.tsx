import { useQuery } from "@tanstack/react-query";
import {
  type AgainstReadingDay,
  InstructorService,
  type PointOut,
  type RowOut,
  type Stage,
  type Standing,
  type Verdict,
} from "@/client";
import { errorMessage } from "@/packages/shared/errorMessage";

const DASHBOARD_EVERY_MS = 10_000;

const dashboardKey = (group: string) => [
  "instructor",
  "groups",
  group,
  "dashboard",
];

const STAGE_IN_WORDS: Record<Stage, string> = {
  "not-started": "Not started",
  answering: "Answering",
  "waiting-for-the-break": "Waiting for the break",
  finished: "Finished",
  "no-question-set": "No question set",
};

const ARROW: Record<AgainstReadingDay, string> = {
  above: "↑",
  same: "=",
  below: "↓",
};

const AGAINST_IN_WORDS: Record<AgainstReadingDay, string> = {
  above: "Above the Reading Day level",
  same: "The same as the Reading Day level",
  below: "Below the Reading Day level",
};

export function Dashboard({ group }: { group: string }) {
  const dashboard = useQuery({
    queryKey: dashboardKey(group),
    queryFn: async () =>
      (await InstructorService.dashboard({ path: { group } })).data,
    refetchInterval: DASHBOARD_EVERY_MS,
  });
  if (dashboard.error)
    return (
      <p role="alert" className="w-full text-sm text-destructive">
        {errorMessage(dashboard.error)}
      </p>
    );
  if (!dashboard.data) return null;
  return (
    <div className="w-full overflow-x-auto">
      <table
        className="w-full text-left text-sm"
        aria-label={`Students of ${group}`}
      >
        <thead className="text-muted-foreground">
          <tr>
            <th className="p-2 font-medium">Student</th>
            <th className="p-2 font-medium">Question</th>
            <th className="p-2 font-medium">Time</th>
            <th className="p-2 font-medium">Defocus</th>
            <th className="p-2 font-medium">Proposed levels</th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {dashboard.data.rows.map((row) => (
            <StudentRow key={row.github_login} row={row} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

function minutesAndSeconds(seconds: number) {
  const minutes = Math.floor(seconds / 60);
  return `${minutes}:${String(seconds % 60).padStart(2, "0")}`;
}

const RECORD_IN_WORDS: Record<Standing, string> = {
  proposed: "Record proposed",
  validated: "Record validated",
};

function StudentRow({ row }: { row: RowOut }) {
  const away = row.stage !== "answering";
  return (
    <tr
      aria-label={row.name}
      data-stage={row.stage}
      className={
        row.stage === "no-question-set"
          ? "bg-destructive/10"
          : away
            ? "text-muted-foreground"
            : undefined
      }
    >
      <td className="p-2 align-top">
        <p className="font-medium">{row.name}</p>
        <p className="text-xs text-muted-foreground">
          {row.record ? RECORD_IN_WORDS[row.record] : "No record"}
        </p>
      </td>
      <td
        className="whitespace-nowrap p-2 align-top"
        data-testid="dashboard-question"
      >
        {row.current
          ? `Question ${row.current.number} of ${row.current.total}, ${row.current.competency}`
          : STAGE_IN_WORDS[row.stage]}
      </td>
      <td className="whitespace-nowrap p-2 align-top">
        {row.current && <Time current={row.current} />}
      </td>
      <td className="p-2 align-top" data-testid="dashboard-defocus">
        {minutesAndSeconds(row.defocus_seconds ?? 0)}
      </td>
      <td className="p-2 align-top">
        <ul className="flex flex-wrap gap-2">
          {row.points?.map((point) => (
            <Point key={point.question} point={point} record={row.record} />
          ))}
        </ul>
      </td>
    </tr>
  );
}

function Time({ current }: { current: NonNullable<RowOut["current"]> }) {
  const over = current.seconds_spent > current.budget_minutes * 60;
  return (
    <span className={over ? "font-medium text-destructive" : undefined}>
      {minutesAndSeconds(current.seconds_spent)} of {current.budget_minutes}:00
    </span>
  );
}

const VERDICT_IN_WORDS: Record<Verdict, string> = {
  yes: "yes",
  "not-yet": "not yet",
};

function proposed(point: PointOut) {
  if (point.pending) return "proposal pending";
  if (point.verdict) {
    const judged =
      point.type === "changed-constraint"
        ? "towards the top Band"
        : "justified";
    return `${judged}: ${VERDICT_IN_WORDS[point.verdict]}`;
  }
  return point.level ?? "";
}

function Point({
  point,
  record,
}: {
  point: PointOut;
  record: RowOut["record"];
}) {
  const against = point.against_reading_day;
  const flags = [
    point.borderline && "borderline",
    point.strong_after_defocus && "strong after Defocus",
  ].filter(Boolean);
  return (
    <li className="rounded-md border px-2 py-1" data-testid="dashboard-point">
      <span className="font-medium">
        {point.question}
        {point.point && ` ${point.point}`}:
      </span>{" "}
      <span className={point.pending ? "italic" : undefined}>
        {proposed(point)}
      </span>
      {against && (
        <span title={AGAINST_IN_WORDS[against]}> {ARROW[against]}</span>
      )}
      {point.reading_day_level && (
        <span className="text-xs text-muted-foreground">
          {" "}
          (Reading Day{record === "proposed" && ", proposed"}:{" "}
          {point.reading_day_level})
        </span>
      )}
      {point.follow_up_pending && (
        <span className="italic"> (follow-up: proposal pending)</span>
      )}
      {flags.length > 0 && (
        <span className="ml-1 rounded bg-amber-100 px-1 text-amber-900">
          {flags.join(", ")}
        </span>
      )}
    </li>
  );
}
