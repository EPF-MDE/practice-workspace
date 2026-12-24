import type { CanDoOut, EndingOut } from "@/client";
import { ChooseAnAnswer } from "./ChooseAnAnswer";
import { ErrorAlert } from "./ErrorAlert";
import { SentAnswer } from "./SentAnswer";
import { useEnding } from "./useEnding";

type EndingProps = { studentId: number; over: string; solo: boolean };

export function Ending(props: EndingProps) {
  const ending = useEnding();
  if (!ending.data) return <ErrorAlert error={ending.error} />;
  return (
    <div data-testid="eval-end" data-screen={ending.data.screen}>
      <Shown ending={ending.data} {...props} />
    </div>
  );
}

function Shown({
  ending,
  studentId,
  over,
  solo,
}: EndingProps & { ending: EndingOut }) {
  if (ending.can_do) return <CanDo canDo={ending.can_do} solo={solo} />;
  if (ending.screen === "only-dont-know")
    return <OnlyDontKnow over={over} solo={solo} />;
  if (ending.screen === "no-answer") return <NoAnswer over={over} />;
  return (
    <ChooseAnAnswer
      competencies={ending.competencies ?? []}
      studentId={studentId}
      over={over}
    />
  );
}

function CanDo({ canDo, solo }: { canDo: CanDoOut; solo: boolean }) {
  return (
    <section className="flex flex-col gap-10 py-6 sm:py-12">
      <h2 className="text-3xl leading-snug font-semibold text-balance wrap-anywhere sm:text-4xl sm:leading-snug">
        I can {canDo.i_can}
      </h2>
      <figure className="flex flex-col gap-2">
        <figcaption className="text-sm text-muted-foreground">
          My proof, as I answered it
        </figcaption>
        <SentAnswer sent={canDo.sent} className="text-lg leading-relaxed" />
      </figure>
      <div className="text-sm text-muted-foreground">
        <p>The Instructor has not read your answers yet.</p>
        <WhatComesNext solo={solo} />
      </div>
    </section>
  );
}

function OnlyDontKnow({ over, solo }: { over: string; solo: boolean }) {
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-xl font-semibold">Your Eval is over</h2>
      <p>{over} Every answer you sent is stored.</p>
      <p>
        You answered "I don't know" each time. Saying so is honest, and it shows
        what to work on next.
      </p>
      <WhatComesNext solo={solo} />
    </section>
  );
}

function NoAnswer({ over }: { over: string }) {
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-xl font-semibold">You sent no answer</h2>
      <p>{over} If something went wrong, tell the Instructor.</p>
    </section>
  );
}

function WhatComesNext({ solo }: { solo: boolean }) {
  return (
    <p>
      {!solo && "The debrief follows. "}Your Bands come with your Feedback
      Letter.
    </p>
  );
}
