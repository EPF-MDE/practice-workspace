export function EndScreen() {
  return (
    <section data-testid="eval-end" className="flex flex-col gap-3">
      <h2 className="text-xl font-semibold">Your Eval is over</h2>
      <p>Every answer you sent is stored.</p>
      <p>The debrief follows. Your Bands come with your Feedback Letter.</p>
    </section>
  );
}

export function BreakNext() {
  return (
    <section data-testid="eval-break-next" className="flex flex-col gap-3">
      <h2 className="text-xl font-semibold">The break comes next</h2>
      <p>
        You have answered every question before the break. The Instructor starts
        it for the whole Group: this page follows, no need to reload.
      </p>
    </section>
  );
}

export function OnBreak({ backAt }: { backAt: string | null }) {
  return (
    <section data-testid="eval-break" className="flex flex-col gap-3">
      <h2 className="text-xl font-semibold">
        {backAt ? `Break, back at ${backAt}` : "Break"}
      </h2>
      <p>
        Your clock is stopped and the question is hidden. Everyone continues
        when the Instructor resumes the session.
      </p>
    </section>
  );
}

export function NoQuestionSet() {
  return (
    <section data-testid="eval-no-question-set" className="flex flex-col gap-3">
      <h2 className="text-xl font-semibold">Call the Instructor</h2>
      <p>
        Your questions are not ready. Raise your hand: the Instructor knows, and
        will sort it out with you.
      </p>
    </section>
  );
}
