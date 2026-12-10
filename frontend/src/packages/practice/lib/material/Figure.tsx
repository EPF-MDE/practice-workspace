import { cn } from "@/lib/utils";
import { Html } from "@/packages/shared/Html";
import type { CodePiece, Excerpt, FigurePiece } from "./pieces";

function Lines({ excerpt: { html, firstLine, wraps } }: { excerpt: Excerpt }) {
  if (firstLine === undefined)
    return (
      <code
        className={cn(
          "block px-3",
          wraps ? "whitespace-pre-wrap wrap-anywhere" : "w-max min-w-full"
        )}
        // oxlint-disable-next-line react/no-danger -- the back end renders it with markdown-it, raw HTML disabled, and Pygments, so it holds only escaped code and its token spans
        dangerouslySetInnerHTML={{ __html: html }}
      />
    );
  const lines = html
    .split("\n")
    .map((line, index) => ({ line, number: firstLine + index }));
  return (
    <code className="block w-max min-w-full pr-3">
      {lines.map(({ line, number }) => (
        <span
          key={number}
          data-line={number}
          className="before:sticky before:left-0 before:mr-3 before:inline-block before:w-14 before:border-r before:bg-muted before:pr-3 before:text-right before:text-muted-foreground before:content-[attr(data-line)]"
          // oxlint-disable-next-line react/no-danger -- one line of the back end's highlighted code: Pygments closes every token span at the end of a line
          dangerouslySetInnerHTML={{ __html: `${line}\n` }}
        />
      ))}
    </code>
  );
}

function Code({ piece, label }: { piece: CodePiece; label?: string }) {
  return (
    <div className="overflow-hidden rounded-md border text-sm">
      {(label || piece.source) && (
        <div className="flex flex-wrap gap-x-3 border-b px-3 py-2">
          {label && <span className="font-semibold">{label}</span>}
          {piece.source && <Html html={piece.source} />}
        </div>
      )}
      {piece.excerpts.map((excerpt, index) => (
        <pre
          // oxlint-disable-next-line react/no-array-index-key -- the excerpts of one source come in the content file's fixed order: the position is their identity
          key={index}
          className="overflow-x-auto bg-muted py-3 not-last:border-b"
        >
          <Lines excerpt={excerpt} />
        </pre>
      ))}
    </div>
  );
}

export function Figure({
  piece,
  label,
}: {
  piece: FigurePiece;
  label?: string;
}) {
  if (piece.kind === "code") return <Code piece={piece} label={label} />;
  return (
    <>
      {label && <p className="mb-1 text-sm font-semibold">{label}</p>}
      <Html html={piece.html} className="schema" />
    </>
  );
}
