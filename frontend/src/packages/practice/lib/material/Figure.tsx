import { Html } from "@/packages/shared/Html";
import type { CodePiece, FigurePiece } from "./pieces";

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
          <code className="block w-max min-w-full px-3">{excerpt}</code>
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
