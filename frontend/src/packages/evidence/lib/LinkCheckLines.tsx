import type { LinkCheck, LinkVerification } from "@/client";

const VERIFIED: LinkVerification = "verified";

const CHECKS = [
  ["exists", "It exists"],
  ["on_the_evidence_project", "It is on your Evidence Project"],
  ["own_work", "It is your own work"],
  ["before_the_reading_day", "It dates from before the Reading Day"],
] as const satisfies readonly (readonly [keyof LinkCheck, string])[];

const NOT_INVALID =
  "“Not verified” only says what the Practice workspace could not check: it refuses nothing, and the Reading Day reads your link in any case.";

export function LinkCheckLines({ check }: { check: LinkCheck }) {
  return (
    <div
      data-testid={`link-check-${check.point}`}
      className="flex flex-col gap-1 border-l-2 pl-3 text-sm text-muted-foreground"
    >
      <span>
        The link you gave at the top level, as far as it can be checked:
      </span>
      <ul className="pl-1">
        {CHECKS.map(([name, label]) => {
          const verified = check[name] === VERIFIED;
          return (
            <li key={name} data-testid={`link-check-${check.point}-${name}`}>
              {verified ? "✓" : "–"} {label}:{" "}
              <span className={verified ? "text-foreground" : undefined}>
                {verified ? "verified" : "not verified"}
              </span>
            </li>
          );
        })}
      </ul>
      <span className="text-xs">{NOT_INVALID}</span>
    </div>
  );
}
