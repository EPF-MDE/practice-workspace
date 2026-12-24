import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import {
  type AgainstReadingDay,
  InstructorService,
  type PointOut,
  type ProposalsStatus,
  type RowOut,
  type Stage,
  type Standing,
} from "@/client";
import { Button } from "@/components/ui/button";
import { errorMessage } from "@/packages/shared/errorMessage";
import { AtTheDesk } from "./AtTheDesk";
import { CallList, type Opened, type Opening } from "./CallList";
import { Debrief } from "./Debrief";
import { answers } from "./counts";
import { REFRESH_EVERY_MS, dashboardKey } from "./instructorKeys";
import { minutesAndSeconds } from "./minutesAndSeconds";
import { proposed } from "./proposed";
import { StudentDetail } from "./StudentDetail";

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
  const [opened, setOpened] = useState<Opened | null>(null);
  const dashboard = useQuery({
    queryKey: dashboardKey(group),
    queryFn: async () =>
      (await InstructorService.dashboard({ path: { group } })).data,
    refetchInterval: REFRESH_EVERY_MS,
  });
  if (dashboard.error)
    return (
      <p role="alert" className="w-full text-sm text-destructive">
        {errorMessage(dashboard.error)}
      </p>
    );
  if (!dashboard.data) return null;
  return (
    <div className="flex w-full flex-col gap-3">
      <StatusLine status={dashboard.data.proposals} />
      <CallList
        group={group}
        list={dashboard.data.call_list}
        answersWaiting={dashboard.data.proposals.answers_waiting}
        opened={opened}
        onOpen={setOpened}
      />
      {opened && (
        <StudentDetail
          key={opened.githubId}
          group={group}
          githubId={opened.githubId}
          question={opened.question}
          onClose={() => setOpened(null)}
        />
      )}
      <EveryStudent
        group={group}
        rows={dashboard.data.rows}
        opened={opened}
        onOpen={setOpened}
      />
      {dashboard.data.debrief && (
        <Debrief group={group} debrief={dashboard.data.debrief} />
      )}
    </div>
  );
}

function EveryStudent({
  group,
  rows,
  opened,
  onOpen,
}: Opening & { rows: RowOut[] }) {
  return (
    <details>
      <summary className="cursor-pointer text-sm font-medium">
        Every Student
      </summary>
      <div className="overflow-x-auto">
        <table
          className="w-full text-left text-sm"
          aria-label={`Students of ${group}`}
        >
          <DashboardHead />
          <tbody className="divide-y">
            {rows.map((row) => (
              <StudentRow
                key={row.github_login}
                group={group}
                row={row}
                opened={opened?.githubId === row.github_id}
                onOpen={(open) =>
                  onOpen(open ? { githubId: row.github_id } : null)
                }
              />
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

function StatusLine({ status }: { status: ProposalsStatus }) {
  const seconds = status.last_batch_asked_seconds_ago;
  return (
    <p className="text-sm" data-testid="dashboard-status-line">
      Claude Code:{" "}
      {seconds === null
        ? "no batch asked for since the Instance started"
        : `last batch asked for ${ago(seconds)}`}
      , {answers(status.answers_waiting)} waiting
    </p>
  );
}

function ago(seconds: number) {
  return seconds < 60
    ? `${seconds} s ago`
    : `${Math.floor(seconds / 60)} min ago`;
}

function DashboardHead() {
  return (
    <thead className="text-muted-foreground">
      <tr>
        <th className="p-2 font-medium">Student</th>
        <th className="p-2 font-medium">Question</th>
        <th className="p-2 font-medium">Time</th>
        <th className="p-2 font-medium">Defocus</th>
        <th className="p-2 font-medium">Proposed levels</th>
        <th className="p-2 font-medium">
          <span className="sr-only">Desk</span>
        </th>
      </tr>
    </thead>
  );
}

const RECORD_IN_WORDS: Record<Standing, string> = {
  proposed: "Record proposed",
  validated: "Record validated",
};

function StudentRow({ group, row, opened, onOpen }: RowProps) {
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
      <NameCell row={row} />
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
      <RowActions group={group} row={row} opened={opened} onOpen={onOpen} />
    </tr>
  );
}

type RowProps = {
  group: string;
  row: RowOut;
  opened: boolean;
  onOpen: (open: boolean) => void;
};

function NameCell({ row }: { row: RowOut }) {
  return (
    <td className="p-2 align-top">
      <p className="font-medium">{row.name}</p>
      {row.solo_session && (
        <p className="text-xs font-medium" data-testid="dashboard-solo-session">
          In a Solo session
        </p>
      )}
      <p className="text-xs text-muted-foreground">
        {row.record ? RECORD_IN_WORDS[row.record] : "No record"}
      </p>
    </td>
  );
}

function RowActions({ group, row, opened, onOpen }: RowProps) {
  return (
    <td className="p-2 align-top">
      <div className="flex flex-col gap-1">
        <Button
          size="sm"
          variant="outline"
          aria-expanded={opened}
          onClick={() => onOpen(!opened)}
        >
          Detail
        </Button>
        <AtTheDesk
          group={group}
          githubId={row.github_id}
          atTheDesk={row.at_the_desk}
        />
      </div>
    </td>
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
        {point.question} {point.point}:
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
