import type { ProposalOut } from "@/client";
import { inWords } from "./proposed";

export function Proposal({
  proposal,
  withLink,
}: {
  proposal: ProposalOut;
  withLink: boolean;
}) {
  const flags = [
    proposal.borderline && "borderline",
    proposal.strong_after_defocus && "strong after Defocus",
  ].filter(Boolean);
  return (
    <div className="flex flex-col gap-1" data-testid="detail-proposal">
      <p className="font-medium">AI's proposal</p>
      <p className="flex flex-wrap gap-x-1">
        {`“${inWords(proposal)}”`}
        {flags.length > 0 && (
          <span className="rounded bg-amber-100 px-1 text-amber-900">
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
      <p className="whitespace-pre-line text-muted-foreground">
        {proposal.summary}
      </p>
    </div>
  );
}
