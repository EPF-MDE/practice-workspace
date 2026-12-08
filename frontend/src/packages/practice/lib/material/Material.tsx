import { Html } from "@/packages/shared/Html";
import { Figure } from "./Figure";
import { type FigurePiece, type Piece, piecesOf } from "./pieces";

export type PlacedFigure = { id: string; label: string; piece: FigurePiece };

const NAMES = { schema: "Schema", code: "Code" };

export function placeBeside(stepId: string, pieces: Piece[]): PlacedFigure[] {
  const figures = pieces.filter((piece) => piece.kind !== "text");
  return figures.map((piece) => {
    const alike = figures.filter((other) => other.kind === piece.kind);
    const number = alike.indexOf(piece) + 1;
    return {
      id: `${stepId}-${piece.kind}-${number}`,
      label:
        alike.length > 1 ? `${NAMES[piece.kind]} ${number}` : NAMES[piece.kind],
      piece,
    };
  });
}

function bringIntoView(id: string) {
  const figure = document.getElementById(id);
  figure?.focus({ preventScroll: true });
  figure?.scrollIntoView({ block: "nearest" });
}

function Pointer({ figure: { id, label } }: { figure: PlacedFigure }) {
  return (
    <button
      type="button"
      className="flex w-fit items-center gap-1 rounded-md border bg-muted px-2 py-0.5 text-sm hover:bg-background"
      onClick={() => bringIntoView(id)}
    >
      {label}
      <span aria-hidden="true">→</span>
    </button>
  );
}

export function Material({
  pieces,
  beside = [],
}: {
  pieces: Piece[];
  beside?: PlacedFigure[];
}) {
  return (
    <div className="flex min-w-0 flex-col gap-3">
      {pieces.map((piece, index) => {
        const placed = beside.find((figure) => figure.piece === piece);
        const key = `${piece.kind}-${index}`;
        if (placed) return <Pointer key={key} figure={placed} />;
        return piece.kind === "text" ? (
          <Html key={key} html={piece.html} />
        ) : (
          <Figure key={key} piece={piece} />
        );
      })}
    </div>
  );
}

export function MaterialHtml({ html }: { html: string }) {
  return <Material pieces={piecesOf(html)} />;
}

export function FigureColumn({ figures }: { figures: PlacedFigure[] }) {
  return (
    <div className="sticky top-[calc(var(--path-bar)+1rem)] flex max-h-[calc(100dvh-var(--path-bar)-2rem)] min-w-0 flex-col gap-4 self-start overflow-y-auto">
      {figures.map(({ id, label, piece }) => (
        <div
          key={id}
          id={id}
          tabIndex={-1}
          className="shrink-0 rounded-md border-2 border-transparent outline-none focus:border-ring"
        >
          <Figure
            piece={piece}
            label={
              piece.kind === "code" || /\d$/.test(label) ? label : undefined
            }
          />
        </div>
      ))}
    </div>
  );
}
