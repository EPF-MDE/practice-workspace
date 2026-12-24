import { useCallback, useState } from "react";
import type { EvalScreenOut } from "@/client";
import { Button } from "@/components/ui/button";
import { type Fields, FieldInputs } from "./AnswerFields";
import { useCopyToast } from "./clipboard";
import { DefocusPanel } from "./DefocusPanel";
import { ErrorAlert } from "./ErrorAlert";
import { usePassing } from "./usePassing";
import { useSampleDefocus } from "./useSampleDefocus";

const WORDING = `Try the page on this question before your first one:
1. Paste your Evidence Project's link into the Link field.
2. Try to paste something into your answer.
3. Leave this window for about 10 seconds, come back, and say why.`;

const SAMPLE_KEPT =
  "In a real question, it is kept with that answer, and never lowers a Band by itself. Here, nothing is kept.";

function isHttpsLink(link: string) {
  return /^https:\/\/\S+$/.test(link.trim());
}

function useSampleTasks() {
  const [fields, setFields] = useState<Fields>({ text: "", link: "" });
  const [linkPasted, setLinkPasted] = useState(false);
  const [pasteTried, setPasteTried] = useState(false);
  const away = useSampleDefocus();
  const onPasteRefused = useCallback(() => setPasteTried(true), []);
  const tasks = [
    {
      task: "Paste your Evidence Project's link",
      done: linkPasted && isHttpsLink(fields.link),
    },
    { task: "Try to paste into your answer", done: pasteTried },
    { task: "Declare a short Defocus", done: away.declared },
  ];
  const onLinkPasted = () => setLinkPasted(true);
  return { fields, setFields, tasks, away, onPasteRefused, onLinkPasted };
}

export function SampleQuestion({
  onPassed,
}: {
  onPassed: (next: EvalScreenOut) => void;
}) {
  const { fields, setFields, tasks, away, onPasteRefused, onLinkPasted } =
    useSampleTasks();
  const { onCopy, toast } = useCopyToast();
  const passing = usePassing("sample", onPassed);

  if (away.asksWhySeconds !== null)
    return (
      <DefocusPanel
        seconds={away.asksWhySeconds}
        onExplain={away.explain}
        kept={SAMPLE_KEPT}
      />
    );
  return (
    <div
      className="flex flex-col gap-6"
      data-testid="eval-sample"
      onCopy={onCopy}
      onCut={onCopy}
    >
      <SampleWording />
      <FieldInputs
        draft={fields}
        callsForALink
        locked={false}
        onChange={setFields}
        onPasteRefused={onPasteRefused}
        onLinkPasted={onLinkPasted}
      />
      <DoneSoFar tasks={tasks} />
      <Button
        type="button"
        className="self-start"
        disabled={!tasks.every(({ done }) => done) || passing.isPending}
        onClick={() => passing.mutate()}
      >
        Start my first question
      </Button>
      <ErrorAlert error={passing.error} />
      {toast}
    </div>
  );
}

function SampleWording() {
  return (
    <section aria-label="Question" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2 text-sm text-muted-foreground">
        <p data-testid="eval-question-number">Sample question</p>
        <p>Never stored nor counted, and no clock</p>
      </div>
      <p className="whitespace-pre-line text-lg">{WORDING}</p>
    </section>
  );
}

function DoneSoFar({ tasks }: { tasks: { task: string; done: boolean }[] }) {
  return (
    <ul aria-label="Done so far" className="flex flex-col gap-1 text-sm">
      {tasks.map(({ task, done }) => (
        <li key={task} data-testid="eval-sample-task" data-done={done}>
          {done ? "✓" : "○"} {task}
          <span className="sr-only">{done ? ": done" : ": not yet"}</span>
        </li>
      ))}
    </ul>
  );
}
