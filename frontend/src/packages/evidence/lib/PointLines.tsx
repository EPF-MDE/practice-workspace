import type { ReactNode } from "react";
import type {
  NothingFound,
  NotVisible,
  PanelFact,
  ReceivedPoint,
} from "@/client";
import { Sentence } from "./Sentence";

function PointLine({
  testId,
  point,
  statement,
  children,
}: {
  testId: string;
  point: string;
  statement: string | null;
  children: ReactNode;
}) {
  return (
    <li data-testid={testId} className="flex flex-col gap-1">
      <span>
        <span className="font-semibold">{point}</span>
        {statement && <>: {statement}</>}
      </span>
      {children}
    </li>
  );
}

function ChangedFiles({ files }: { files: NonNullable<PanelFact["files"]> }) {
  if (files.length === 0) return null;
  return (
    <details className="text-xs text-muted-foreground">
      <summary className="cursor-pointer">The {files.length} files</summary>
      <ul className="pl-4">
        {files.map((file) => (
          <li key={file.path}>
            <code>{file.path}</code>
            {typeof file.additions === "number" && ` +${file.additions}`}
          </li>
        ))}
      </ul>
    </details>
  );
}

function FactItem({
  fact,
  found = false,
  testId,
}: {
  fact: PanelFact;
  found?: boolean;
  testId?: string;
}) {
  return (
    <li data-testid={testId} className="flex flex-col gap-1">
      <span>
        {found && "Found: "}
        <Sentence text={fact.text} />
        {fact.link && (
          <>
            {" "}
            <a
              className="underline"
              href={fact.link}
              target="_blank"
              rel="noreferrer"
            >
              see it
            </a>
          </>
        )}
        {found &&
          fact.received_from &&
          ` (received from the course: ${fact.received_from})`}
      </span>
      <ChangedFiles files={fact.files ?? []} />
    </li>
  );
}

function FoundLine({ point, facts }: { point: PanelFact; facts: PanelFact[] }) {
  return (
    <PointLine
      testId={`fact-${point.point}`}
      point={point.point}
      statement={point.statement}
    >
      <ul className="flex flex-col gap-1 text-muted-foreground">
        {facts.map((fact) => (
          <FactItem
            key={`${fact.credited_to}-${fact.text}`}
            fact={fact}
            found
          />
        ))}
      </ul>
    </PointLine>
  );
}

export function FoundLines({ facts }: { facts: PanelFact[] }) {
  const firsts = facts.filter(
    (fact, at) => facts.findIndex((f) => f.point === fact.point) === at
  );
  return (
    <ul className="flex flex-col gap-2">
      {firsts.map((first) => (
        <FoundLine
          key={first.point}
          point={first}
          facts={facts.filter((fact) => fact.point === first.point)}
        />
      ))}
    </ul>
  );
}

export function ReceivedLine({ point }: { point: ReceivedPoint }) {
  return (
    <PointLine
      testId={`received-${point.point}`}
      point={point.point}
      statement={point.statement}
    >
      <span className="text-muted-foreground">
        <span className="rounded bg-amber-100 px-1 text-amber-900">
          received from the course
        </span>{" "}
        <Sentence text={point.text} />
      </span>
      <ul className="list-disc pl-5 text-muted-foreground">
        {point.facts.map((fact) => (
          <FactItem
            key={`${fact.credited_to}-${fact.text}`}
            fact={fact}
            testId={`fact-${fact.point}`}
          />
        ))}
      </ul>
    </PointLine>
  );
}

export function NothingFoundLine({ point }: { point: NothingFound }) {
  return (
    <PointLine
      testId={`nothing-found-${point.point}`}
      point={point.point}
      statement={point.statement}
    >
      <span className="text-muted-foreground">
        Nothing found yet.
        {point.to_get_there && <> To get there: {point.to_get_there}</>}
      </span>
    </PointLine>
  );
}

export function NotVisibleLine({ point }: { point: NotVisible }) {
  return (
    <PointLine
      testId={`not-visible-${point.point}`}
      point={point.point}
      statement={point.statement}
    >
      <span className="text-muted-foreground">{point.text}</span>
    </PointLine>
  );
}
