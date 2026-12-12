import type { AnswerBlock, FieldBlock, StepOut, WaitingBlock } from "@/client";
import {
  ExampleDrawingView,
  ReferenceDrawingView,
  StudentCanvas,
} from "@/packages/drawing/DrawingBlocks";
import { cn } from "@/lib/utils";
import { Html, plainText } from "@/packages/shared/Html";
import { ChoiceField, choiceVerdict, type Verdict } from "./ChoiceField";
import { Material, MaterialHtml, type PlacedFigure } from "./material/Material";
import type { Piece } from "./material/pieces";

type Fields = {
  fields: Record<string, string>;
  update: (id: string, value: string) => void;
  readOnly: boolean;
};

function FieldInput({
  step,
  block,
  fields,
  update,
  readOnly,
}: Fields & { step: StepOut; block: FieldBlock }) {
  if (block.kind === "choice")
    return (
      <ChoiceField
        step={step}
        block={block}
        value={fields[block.id]}
        disabled={readOnly}
        onPick={(option) => update(block.id, option)}
      />
    );
  const shared = {
    name: block.id,
    "aria-label": plainText(block.label_html),
    className: "rounded-md border p-2",
    value: fields[block.id] ?? "",
    readOnly,
  };
  return block.kind === "text" ? (
    <textarea
      {...shared}
      rows={4}
      onChange={(event) => update(block.id, event.target.value)}
    />
  ) : (
    <input
      {...shared}
      onChange={(event) => update(block.id, event.target.value)}
    />
  );
}

const VERDICT: Record<Verdict, { heading: string; rule: string }> = {
  correct: { heading: "That's right.", rule: "border-l-success" },
  wrong: { heading: "Not quite.", rule: "border-l-destructive" },
};

function Answer({ step, block }: { step: StepOut; block: AnswerBlock }) {
  if (block.locked)
    return (
      <p
        data-testid="answer-locked"
        className="rounded-lg border border-dashed p-4 text-muted-foreground"
      >
        The Instructor's answer shows here once you have sent yours.
      </p>
    );
  const verdict = choiceVerdict(step);
  return (
    <div
      data-testid="answer"
      data-verdict={verdict ?? undefined}
      className={cn(
        "rounded-lg border bg-muted p-4",
        verdict && ["border-l-4", VERDICT[verdict].rule]
      )}
    >
      {verdict && (
        <p className="mb-1 font-semibold">{VERDICT[verdict].heading}</p>
      )}
      <h3 className="mb-2 font-semibold">The Instructor's answer</h3>
      <MaterialHtml html={block.html ?? ""} />
    </div>
  );
}

function Waiting({ step, block }: { step: StepOut; block: WaitingBlock }) {
  return (
    <div
      data-testid="waiting"
      className="flex flex-col gap-2 rounded-lg border border-dashed p-4 text-muted-foreground"
    >
      <Html html={block.html} />
      <a className="text-sm underline" href={`#${block.step}`}>
        Go to {step.waits_for?.title ?? block.step}
      </a>
    </div>
  );
}

export type StepBlockProps = Fields & {
  studentId: number;
  competency: string;
  step: StepOut;
  block: StepOut["blocks"][number];
  pieces: Piece[];
  beside: PlacedFigure[];
  closed: boolean;
  licenseKey: string;
};

export function StepBlock(props: StepBlockProps) {
  const { studentId, competency, step, block, closed, licenseKey } = props;
  const drawing = { studentId, competency, step, closed, licenseKey };
  switch (block.type) {
    case "point":
      return null;
    case "markdown":
      return <Material pieces={props.pieces} beside={props.beside} />;
    case "field":
      return (
        <div className="flex flex-col gap-1">
          <Html html={block.label_html} className="field-label" />
          <FieldInput
            step={step}
            block={block}
            fields={props.fields}
            update={props.update}
            readOnly={props.readOnly}
          />
        </div>
      );
    case "answer":
      return <Answer step={step} block={block} />;
    case "waiting":
      return <Waiting step={step} block={block} />;
    case "example-drawing":
      return <ExampleDrawingView block={block} licenseKey={licenseKey} />;
    case "canvas":
      return <StudentCanvas {...drawing} block={block} />;
    case "reference-drawing":
      return <ReferenceDrawingView {...drawing} block={block} />;
    default:
      return null;
  }
}
