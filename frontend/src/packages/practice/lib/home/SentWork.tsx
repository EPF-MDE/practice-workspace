import { Link } from "@tanstack/react-router";
import type { ReactNode } from "react";
import type { CompetencyPage, FieldBlock, StepOut } from "@/client";
import { Html } from "@/packages/shared/Html";

function StepLink({
  page,
  step,
  children,
}: {
  page: CompetencyPage;
  step: StepOut;
  children: ReactNode;
}) {
  return (
    <Link
      to="/competencies/$competency"
      params={{ competency: page.competency }}
      hash={step.id}
      className="underline underline-offset-2"
    >
      {children}
    </Link>
  );
}

type Props = { page: CompetencyPage; step: StepOut };

function TransferAnswers({ step }: { step: StepOut }) {
  const fields = step.blocks.filter(
    (block): block is FieldBlock & { type: "field" } => block.type === "field"
  );
  return (
    <dl className="flex flex-col gap-2 wrap-anywhere">
      {fields.map((field) => (
        <div key={field.id}>
          <dt className="text-xs text-muted-foreground">
            <Html html={field.label_html} />
          </dt>
          <dd className="whitespace-pre-wrap">
            {step.sent?.fields[field.id]?.trim() || "Left empty"}
          </dd>
        </div>
      ))}
    </dl>
  );
}

export function TransferSent({ page, step }: Props) {
  return (
    <section data-testid="home-transfer" className="flex flex-col gap-2">
      <h3 className="font-semibold">Your Transfer</h3>
      {step.sent ? (
        <>
          <TransferAnswers step={step} />
          <p className="text-xs text-muted-foreground">
            Sent {new Date(step.sent.sent_at).toLocaleString()}.{" "}
            <StepLink page={page} step={step}>
              {page.closed ? "See it on the path" : "Change it"}
            </StepLink>
          </p>
        </>
      ) : (
        <p className="text-muted-foreground">
          Not sent yet{step.optional && "; it is optional"}. What you send shows
          here.{" "}
          <StepLink page={page} step={step}>
            Open “{step.title}”
          </StepLink>
        </p>
      )}
    </section>
  );
}

function PlanText({ text }: { text: string }) {
  return text.trim() ? (
    <p className="whitespace-pre-wrap wrap-anywhere">{text}</p>
  ) : (
    <p>Nothing left to plan: every point you rated is done.</p>
  );
}

export function PlanSent({ page, step }: Props) {
  const { evidence_plan: sent, evidence_plan_draft: draft } = page;
  if (!sent && !page.self_assessment)
    return (
      <p className="text-muted-foreground">
        It fills as you send your Self-assessment.{" "}
        <StepLink page={page} step={step}>
          Open “{step.title}”
        </StepLink>
      </p>
    );
  return (
    <>
      <PlanText text={sent ? sent.text : draft} />
      <p className="text-xs text-muted-foreground">
        {sent
          ? `${sent.confirmed ? "Confirmed" : "Sent"} ${new Date(sent.sent_at).toLocaleString()}.`
          : "Drafted from your Self-assessment, not sent yet."}{" "}
        <StepLink page={page} step={step}>
          {page.reading_day_passed
            ? "See it on the path"
            : sent
              ? "Change it"
              : "Confirm it"}
        </StepLink>
      </p>
    </>
  );
}
