import { AGENT_WORKFLOWS, type Attempt, itemKindOf, type Kind } from "./runs";
import { GRACE_MINUTES, IN_PROGRESS } from "./stuck";

const STATUS_TAG = "<!-- factory:status -->";

const triggersFor = (kind: Kind): string[] =>
  AGENT_WORKFLOWS.filter(({ reach }) => itemKindOf(reach) === kind).map(
    ({ trigger }) => trigger
  );

const labels = (names: string[]): string =>
  names.map((name) => `\`${name}\``).join(" or ");

export const commentOn = (
  item: { kind: Kind },
  died: Attempt | null
): string => {
  const outcome =
    died === null
      ? `\`${IN_PROGRESS}\` has been on this ${item.kind} for over ${GRACE_MINUTES} minutes, and the sweep finds no factory run on it, running or ended.`
      : `The factory run that had this ${item.kind} ended **${died.conclusion ?? "without a conclusion"}** — [logs](${died.url}) — and left \`${IN_PROGRESS}\` on it.`;
  const retry =
    died === null
      ? `Re-add the label that started it, ${labels(triggersFor(item.kind))}, to retry.`
      : `Re-add \`${died.trigger}\` to retry.`;
  return `${outcome} Nothing is working on it now, so it is \`agent:blocked\`. ${retry} ${STATUS_TAG}`;
};
