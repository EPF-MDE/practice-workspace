import { useId } from "react";
import type { AnsweredOut, CompetencyAnsweredOut } from "@/client";
import { Button } from "@/components/ui/button";
import { Html } from "@/packages/shared/Html";
import { FinishTheSentence } from "./FinishTheSentence";
import { SentAnswer } from "./SentAnswer";
import { useCanDoDraft } from "./useEnding";

export function ChooseAnAnswer({
  competencies,
  studentId,
  over,
}: {
  competencies: CompetencyAnsweredOut[];
  studentId: number;
  over: string;
}) {
  const { draft, change } = useCanDoDraft(studentId);
  const chosen = competencies
    .flatMap(({ answered }) => answered)
    .find(({ number }) => number === draft.number);
  if (chosen)
    return (
      <FinishTheSentence
        chosen={chosen}
        studentId={studentId}
        iCan={draft.i_can}
        onChange={(i_can) => change({ i_can })}
        onChooseAnother={() => change({ number: null })}
      />
    );
  return (
    <section className="flex flex-col gap-8">
      <Intro over={over} />
      {competencies.map((competency) => (
        <OfACompetency
          key={competency.competency}
          competency={competency}
          onChoose={(number) => change({ number })}
        />
      ))}
    </section>
  );
}

function Intro({ over }: { over: string }) {
  return (
    <div className="flex flex-col gap-3">
      <h2 className="text-2xl font-semibold text-balance">
        Choose one answer that shows something you can do
      </h2>
      <p>{over} Every answer you sent is stored.</p>
      <p>
        Above each answer is the point of the Course it was about. The
        Instructor has not read your answers yet, so nothing here says that one
        is right.
      </p>
    </div>
  );
}

function OfACompetency({
  competency: { competency, title, answered },
  onChoose,
}: {
  competency: CompetencyAnsweredOut;
  onChoose: (number: number) => void;
}) {
  const heading = useId();
  return (
    <section aria-labelledby={heading} className="flex flex-col gap-3">
      <h3 id={heading} className="font-medium">
        {competency}, {title}
      </h3>
      <ul className="flex flex-col gap-4">
        {answered.map((question) => (
          <Choice
            key={question.number}
            question={question}
            onChoose={() => onChoose(question.number)}
          />
        ))}
      </ul>
    </section>
  );
}

function Choice({
  question: { number, statement_html, sent },
  onChoose,
}: {
  question: AnsweredOut;
  onChoose: () => void;
}) {
  const statement = useId();
  return (
    <li
      data-testid="eval-choice"
      data-number={number}
      className="flex flex-col gap-3 rounded-md border p-4"
    >
      {statement_html && (
        <div id={statement} className="text-sm text-muted-foreground">
          <Html html={statement_html} />
        </div>
      )}
      <SentAnswer sent={sent} startOnly />
      <Button
        type="button"
        variant="outline"
        size="sm"
        className="self-start"
        aria-describedby={statement_html ? statement : undefined}
        onClick={onChoose}
      >
        Choose this answer
      </Button>
    </li>
  );
}
