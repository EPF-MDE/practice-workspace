import type { AnswerOut, PointOut, ProposalOut } from "@/client";
import { judged } from "./proposed";

export function AnswerAndProposal({
  answer,
  type,
  followUpLink,
}: {
  answer: AnswerOut;
  type: PointOut["type"];
  followUpLink?: string;
}) {
  return (
    <div className="grid gap-4 text-sm md:grid-cols-2">
      <div className="flex flex-col gap-1" data-testid="detail-answer-text">
        <p className="font-medium">
          {answer.follow_up ? "Answer to the follow-up" : "Answer"}
        </p>
        {answer.dont_know ? (
          <p className="italic">I don't know</p>
        ) : (
          <p className="whitespace-pre-wrap">{answer.text}</p>
        )}
        {answer.link && (
          <a className="break-all underline" href={answer.link}>
            {answer.link}
          </a>
        )}
        {answer.defocus.length > 0 && (
          <p className="text-muted-foreground">
            Defocus: {answer.defocus.map(inWords).join("; ")}
          </p>
        )}
      </div>
      <div className="flex flex-col gap-1" data-testid="detail-proposal">
        <p className="font-medium">AI's proposal</p>
        {answer.proposal ? (
          <Proposal
            proposal={answer.proposal}
            type={type}
            withLink={Boolean(answer.link ?? followUpLink)}
          />
        ) : (
          <p className="italic">Pending</p>
        )}
      </div>
    </div>
  );
}

function inWords(away: AnswerOut["defocus"][number]) {
  return `${away.seconds} s, ${away.reason || "no reason asked"}`;
}

function Proposal({
  proposal,
  type,
  withLink,
}: {
  proposal: ProposalOut;
  type: PointOut["type"];
  withLink: boolean;
}) {
  const flags = [
    proposal.borderline && "borderline",
    proposal.strong_after_defocus && "strong after Defocus",
  ].filter(Boolean);
  return (
    <>
      <p>
        {proposal.verdict ? judged(type, proposal.verdict) : proposal.level}
        {flags.length > 0 && (
          <span className="ml-1 rounded bg-amber-100 px-1 text-amber-900">
            {flags.join(", ")}
          </span>
        )}
      </p>
      {proposal.quote ? (
        <blockquote className="border-l-2 pl-2 italic">
          {proposal.quote}
        </blockquote>
      ) : (
        <p className="text-muted-foreground">No quote found in the answer.</p>
      )}
      {withLink && <p>{proposal.link_read ? "Link read" : "Link not read"}</p>}
      <p className="text-muted-foreground">{proposal.summary}</p>
    </>
  );
}
