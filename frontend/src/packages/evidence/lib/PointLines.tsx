import type { ReactNode } from "react";
import type {
  FoundPoint,
  NothingFound,
  PanelFact,
  ReceivedPoint,
} from "@/client";
import { NewTabLink } from "./NewTabLink";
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
            <NewTabLink href={fact.link}>see it</NewTabLink>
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

export function NotSeen({ text }: { text: string | null | undefined }) {
  return text ? (
    <span data-testid="not-seen" className="text-xs text-muted-foreground">
      {text}
    </span>
  ) : null;
}

export function ChangedFilesFacts({ facts }: { facts: PanelFact[] }) {
  return (
    <ul
      data-testid="changed-files"
      aria-label="Files you changed"
      className="flex flex-col gap-1 text-muted-foreground"
    >
      {facts.map((fact) => (
        <FactItem key={`${fact.credited_to}-${fact.text}`} fact={fact} />
      ))}
    </ul>
  );
}

export function FoundFacts({ point }: { point: FoundPoint }) {
  return (
    <>
      <ul className="flex flex-col gap-1 text-muted-foreground">
        {point.facts.map((fact) => (
          <FactItem
            key={`${fact.credited_to}-${fact.text}`}
            fact={fact}
            found
          />
        ))}
      </ul>
      <NotSeen text={point.not_seen} />
    </>
  );
}

export function FoundLine({ point }: { point: FoundPoint }) {
  return (
    <PointLine
      testId={`found-${point.point}`}
      point={point.point}
      statement={point.statement}
    >
      <FoundFacts point={point} />
    </PointLine>
  );
}

export function ReceivedFacts({ point }: { point: ReceivedPoint }) {
  return (
    <>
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
      <NotSeen text={point.not_seen} />
    </>
  );
}

export function ReceivedLine({ point }: { point: ReceivedPoint }) {
  return (
    <PointLine
      testId={`received-${point.point}`}
      point={point.point}
      statement={point.statement}
    >
      <ReceivedFacts point={point} />
    </PointLine>
  );
}

export function ToGetThere({ point }: { point: NothingFound }) {
  return point.to_get_there ? (
    <span className="text-muted-foreground">
      To get there: {point.to_get_there}
    </span>
  ) : null;
}
