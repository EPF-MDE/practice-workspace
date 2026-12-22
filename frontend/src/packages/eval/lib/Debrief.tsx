import { Link } from "@tanstack/react-router";
import type { DebriefOut } from "@/client";

function students(count: number) {
  return count === 1 ? "1 Student" : `${count} Students`;
}

function answers(count: number) {
  return count === 1 ? "1 answer" : `${count} answers`;
}

export function Debrief({
  group,
  debrief,
}: {
  group: string;
  debrief: DebriefOut;
}) {
  return (
    <section
      aria-labelledby="debrief-heading"
      className="mt-4 rounded-md border p-3 text-sm"
    >
      <h3 id="debrief-heading" className="font-medium">
        Most missed points, for the debrief
      </h3>
      {debrief.points.length === 0 ? (
        <p className="mt-1 text-muted-foreground">No point missed so far.</p>
      ) : (
        <ol className="mt-1 list-inside list-decimal">
          {debrief.points.map((missed) => (
            <li key={`${missed.competency}/${missed.point}`}>
              {missed.point}: missed by {students(missed.students)}
            </li>
          ))}
        </ol>
      )}
      {debrief.pending > 0 && (
        <p className="mt-1 text-muted-foreground" data-testid="debrief-pending">
          Left out: {answers(debrief.pending)} still waiting for a proposal.
        </p>
      )}
      <Link
        className="mt-2 inline-block underline"
        to="/instructor/debrief/$group"
        params={{ group }}
      >
        The levels per point, to show the Group
      </Link>
    </section>
  );
}
