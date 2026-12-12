import { useMutation, useQueryClient } from "@tanstack/react-query";
import { LoaderCircle } from "lucide-react";
import { useState } from "react";
import { type CompetencyPage, PracticeService, type StepOut } from "@/client";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { isMarked } from "./ChoiceField";
import { ClosingStep } from "./closing/ClosingStep";
import { type DraftScope, drafts, readSteps } from "@/packages/shared/drafts";
import { errorMessage } from "@/packages/shared/errorMessage";
import { plainText } from "@/packages/shared/Html";
import { FigureColumn } from "./material/Material";
import { useStepMaterial } from "./material/useStepMaterial";
import { fieldBlocks, isKind } from "./progress";
import { QuestionField } from "./QuestionField";
import { StepBlock } from "./StepBlock";
import { pathKey } from "@/packages/shared/pathKeys";
import { STEP_COLUMNS } from "@/packages/shared/columns";

type Props = DraftScope & {
  step: StepOut;
  page: CompetencyPage;
  closed: boolean;
  finished: boolean;
  greyed: boolean;
  licenseKey: string;
  onRead: () => void;
};

function useAnswer({ studentId, competency, step }: Props) {
  const scope = { studentId, competency };
  const queryClient = useQueryClient();
  const [fields, setFields] = useState<Record<string, string>>(() => ({
    ...step.sent?.fields,
    ...drafts.get(scope, step.id),
  }));
  const send = useMutation({
    mutationFn: async () =>
      (
        await PracticeService.sendAnswer({
          path: { competency, step_id: step.id },
          body: { fields },
        })
      ).data,
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: pathKey(competency) }),
  });
  const update = (id: string, value: string) => {
    const next = { ...fields, [id]: value };
    setFields(next);
    drafts.set(scope, step.id, next);
  };
  const blocks = fieldBlocks(step);
  const keepsFirstAnswer = blocks.some((block) => isMarked(step, block));
  const changed =
    !step.sent ||
    blocks.some(
      ({ id }) => (fields[id] ?? "") !== (step.sent?.fields[id] ?? "")
    );
  const unanswered =
    step.has_competency_check && !step.sent
      ? blocks.filter(({ id }) => !(fields[id] ?? "").trim())
      : [];
  return {
    fields: keepsFirstAnswer ? (step.sent?.fields ?? fields) : fields,
    update,
    send,
    hasFields: blocks.length > 0,
    changed,
    keepsFirstAnswer,
    unanswered: {
      labels: unanswered.map((block) => plainText(block.label_html)),
      noneAnswered: unanswered.length === blocks.length,
    },
  };
}

function StepHeading({ step }: { step: StepOut }) {
  return (
    <h2 id={`${step.id}-title`} className="text-2xl font-semibold">
      {step.title}
      {step.minutes > 0 && (
        <span className="ml-2 text-base font-normal text-muted-foreground">
          {step.minutes} min
        </span>
      )}
      {step.optional && (
        <span className="ml-2 text-base font-normal text-muted-foreground">
          optional, if you have time
        </span>
      )}
    </h2>
  );
}

function SentVersion({ step, kept }: { step: StepOut; kept?: boolean }) {
  if (!step.sent)
    return (
      <span className="text-sm text-muted-foreground">
        What you type stays in this browser until you send it.
      </span>
    );
  return (
    <span className="text-sm text-muted-foreground" data-testid="sent">
      Version {step.sent.version} sent{" "}
      {new Date(step.sent.sent_at).toLocaleString()}.
      {kept && " A Competency Check keeps your first answer."}
    </span>
  );
}

function Unanswered({
  unanswered: { labels, noneAnswered },
  closed,
}: {
  unanswered: ReturnType<typeof useAnswer>["unanswered"];
  closed: boolean;
}) {
  if (closed || labels.length === 0) return null;
  return (
    <span className="text-sm text-muted-foreground" data-testid="unanswered">
      A Competency Check is sent once: answer every field before you send it.
      {!noneAnswered &&
        ` Still to answer: ${labels.map((label) => `“${label}”`).join(", ")}`}
    </span>
  );
}

function AnswerSendBar({
  step,
  closed,
  answer: { send, changed, keepsFirstAnswer, unanswered },
}: {
  step: StepOut;
  closed: boolean;
  answer: ReturnType<typeof useAnswer>;
}) {
  if (keepsFirstAnswer) return <SentVersion step={step} kept />;
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Button
        className="relative"
        disabled={
          closed || send.isPending || !changed || unanswered.labels.length > 0
        }
        onClick={() => send.mutate()}
      >
        <span className={cn(send.isPending && "invisible")}>
          {step.sent ? "Send my new version" : "Send my answer"}
        </span>
        {send.isPending && (
          <span className="absolute inset-0 flex items-center justify-center gap-2">
            <LoaderCircle
              aria-hidden
              data-testid="spinner"
              className="size-4 motion-safe:animate-spin"
            />
            Sending…
          </span>
        )}
      </Button>
      <SentVersion step={step} />
      <Unanswered unanswered={unanswered} closed={closed} />
      {send.isError && (
        <span role="alert" className="text-sm text-destructive">
          {errorMessage(send.error)}
        </span>
      )}
      <output className="sr-only">{send.isPending && "Sending…"}</output>
    </div>
  );
}

function ReadButton({ studentId, competency, step, finished, onRead }: Props) {
  return (
    <div>
      <Button
        variant="outline"
        disabled={finished}
        onClick={() => {
          readSteps.add({ studentId, competency }, step.id);
          onRead();
        }}
      >
        {finished ? "Read" : "I have read this"}
      </Button>
    </div>
  );
}

function StepBlocks({
  studentId,
  competency,
  step,
  closed,
  licenseKey,
  answer,
  material: { pieces, beside },
}: Props & {
  answer: ReturnType<typeof useAnswer>;
  material: ReturnType<typeof useStepMaterial>;
}) {
  return step.blocks.map((block, index) => (
    <StepBlock
      // oxlint-disable-next-line react/no-array-index-key -- a step's blocks have no id of their own and come in the content file's fixed order: the position is their identity
      key={`${step.id}-${index}`}
      studentId={studentId}
      competency={competency}
      step={step}
      block={block}
      pieces={pieces[index] ?? []}
      beside={beside}
      closed={closed}
      licenseKey={licenseKey}
      fields={answer.fields}
      update={answer.update}
      readOnly={answer.keepsFirstAnswer}
    />
  ));
}

function StepColumn(
  props: Props & {
    answer: ReturnType<typeof useAnswer>;
    material: ReturnType<typeof useStepMaterial>;
  }
) {
  const { studentId, competency, step, closed, answer } = props;
  return (
    <div className="flex min-w-0 flex-col gap-4">
      <StepHeading step={step} />
      <StepBlocks {...props} />
      {answer.hasFields && (
        <AnswerSendBar step={step} closed={closed} answer={answer} />
      )}
      {isKind(step, "read") && <ReadButton {...props} />}
      <QuestionField
        studentId={studentId}
        competency={competency}
        step={step}
        closed={closed}
      />
    </div>
  );
}

function ClosingSection(
  props: Props & { material: ReturnType<typeof useStepMaterial> }
) {
  const { studentId, competency, step, closed } = props;
  const answer = useAnswer(props);
  const material = { ...props.material, beside: [] };
  return (
    <ClosingStep
      studentId={studentId}
      competency={competency}
      step={step}
      page={props.page}
      intro={
        <>
          <StepHeading step={step} />
          <StepBlocks {...props} answer={answer} material={material} />
        </>
      }
      question={
        <QuestionField
          studentId={studentId}
          competency={competency}
          step={step}
          closed={closed}
        />
      }
    />
  );
}

function StepParts(
  props: Props & { material: ReturnType<typeof useStepMaterial> }
) {
  const answer = useAnswer(props);
  const { beside } = props.material;
  return (
    <>
      <StepColumn {...props} answer={answer} />
      {beside.length > 0 && <FigureColumn figures={beside} />}
    </>
  );
}

export function StepSection(props: Props) {
  const { step, greyed } = props;
  const material = useStepMaterial(step);
  const closing = isKind(step, "closing");
  const split = closing ? material.isWide : material.beside.length > 0;

  return (
    <section
      id={step.id}
      aria-labelledby={`${step.id}-title`}
      data-greyed={greyed}
      className={cn(
        "grid w-full scroll-mt-(--path-bar) grid-cols-[minmax(0,1fr)] gap-y-10 border-t pt-8",
        split && STEP_COLUMNS,
        greyed && "opacity-50"
      )}
    >
      {closing ? (
        <ClosingSection {...props} material={material} />
      ) : (
        <StepParts {...props} material={material} />
      )}
    </section>
  );
}
