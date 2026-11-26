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

function ChangedFiles({ fact }: { fact: PanelFact }) {
  const files = fact.files ?? [];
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

function FactDetail({ fact }: { fact: PanelFact }) {
  return (
    <>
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
    </>
  );
}

export function FactLine({ fact }: { fact: PanelFact }) {
  return (
    <PointLine
      testId={`fact-${fact.point}`}
      point={fact.point}
      statement={fact.statement}
    >
      <span className="text-muted-foreground">
        Found: <FactDetail fact={fact} />
        {fact.received_from &&
          ` (received from the course: ${fact.received_from})`}
      </span>
      <ChangedFiles fact={fact} />
    </PointLine>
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
          <li
            key={`${fact.credited_to}-${fact.text}`}
            data-testid={`fact-${fact.point}`}
            className="flex flex-col gap-1"
          >
            <span>
              <FactDetail fact={fact} />
            </span>
            <ChangedFiles fact={fact} />
          </li>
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
