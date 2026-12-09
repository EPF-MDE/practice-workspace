import { CircleCheck, CircleX } from "lucide-react";
import type { FieldBlock, StepOut } from "@/client";
import { cn } from "@/lib/utils";
import { plainText } from "@/packages/shared/Html";

type Mark = "correct" | "your-wrong-answer" | "neutral";

function sentChoice(step: StepOut, block: FieldBlock) {
  return step.sent?.fields[block.id] ?? "";
}

function markOf(step: StepOut, block: FieldBlock, option: string): Mark {
  if (!step.sent || !block.correct) return "neutral";
  if (option === block.correct) return "correct";
  return option === sentChoice(step, block) ? "your-wrong-answer" : "neutral";
}

export function choiceVerdict(step: StepOut): "right" | "wrong" | null {
  const marked = step.blocks.filter(
    (block): block is FieldBlock =>
      block.type === "field" && block.kind === "choice" && !!block.correct
  );
  if (!step.sent || marked.length === 0) return null;
  return marked.every((block) => sentChoice(step, block) === block.correct)
    ? "right"
    : "wrong";
}

function OptionText({ option }: { option: string }) {
  const parts = option.split(/(`[^`]+`)/);
  return (
    <span className="min-w-0 flex-1 wrap-anywhere">
      {parts.map((part, index) =>
        /^`[^`]+`$/.test(part) ? (
          // oxlint-disable-next-line react/no-array-index-key -- the parts of one option never change order: the position is their identity
          <code key={index} className="rounded bg-muted px-1">
            {part.slice(1, -1)}
          </code>
        ) : (
          part
        )
      )}
    </span>
  );
}

function MarkTag({ mark }: { mark: Mark }) {
  if (mark === "neutral") return null;
  const right = mark === "correct";
  const Icon = right ? CircleCheck : CircleX;
  return (
    <span
      className={cn(
        "flex shrink-0 items-center gap-1 text-xs font-medium",
        right ? "text-success" : "text-destructive"
      )}
    >
      <Icon aria-hidden className="size-4" />
      {right ? "Correct" : "Your answer"}
    </span>
  );
}

export function ChoiceField({
  step,
  block,
  value,
  onPick,
}: {
  step: StepOut;
  block: FieldBlock;
  value: string | undefined;
  onPick: (option: string) => void;
}) {
  const marked = !!step.sent && !!block.correct;
  return (
    <div
      role="radiogroup"
      aria-label={plainText(block.label_html)}
      className="flex flex-col gap-2"
    >
      {(block.options ?? []).map((option) => {
        const mark = markOf(step, block, option);
        return (
          <label
            key={option}
            data-mark={marked ? mark : undefined}
            className={cn(
              "flex items-start gap-2 text-sm",
              marked && "rounded-md border px-3 py-2",
              mark === "correct" && "border-success bg-success/10",
              mark === "your-wrong-answer" &&
                "border-destructive bg-destructive/10"
            )}
          >
            <input
              type="radio"
              className="mt-1 shrink-0"
              name={`${step.id}-${block.id}`}
              value={option}
              checked={value === option}
              onChange={() => onPick(option)}
            />
            <OptionText option={option} />
            <MarkTag mark={mark} />
          </label>
        );
      })}
    </div>
  );
}
