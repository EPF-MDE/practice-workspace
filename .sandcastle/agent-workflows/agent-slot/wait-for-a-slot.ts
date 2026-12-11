import {
  SLOT_STEP,
  type Slots,
  type ThisJob,
  type Turn,
  turnOf,
} from "./slots";

export const WAIT_AT_MOST_MINUTES = 180;
export const UNSEEN_AT_MOST_MINUTES = 5;
const CHECK_EVERY_MS = 60_000;
const CONFIRM_AFTER_MS = 15_000;

export type Clock = {
  now: () => number;
  sleep: (ms: number) => Promise<void>;
};

export type Read = () => Promise<Slots | { failed: string }>;

export type Outcome = "start" | "timed-out" | "unseen";

const noSlotCameFree = (cap: number) =>
  `::error::No agent slot came free in ${WAIT_AT_MOST_MINUTES} minutes: ${cap} agent runs kept them all. The agent did not start. Put the label back to try again.`;

const neverListed = ({ run, runner }: ThisJob) =>
  `::error::GitHub did not list this job as waiting for ${UNSEEN_AT_MOST_MINUTES} minutes: the jobs of its own run, ${run}, never showed runner ${runner} in the "${SLOT_STEP}" step, so this job could not tell its place in line. The agent did not start. Put the label back to try again.`;

const pauseFor = (turn: Turn, cap: number): { line: string; ms: number } => {
  switch (turn.kind) {
    case "start":
      return {
        line: "A slot looks free. Checking once more before taking it.",
        ms: CONFIRM_AFTER_MS,
      };
    case "unseen":
      return {
        line: "GitHub does not list this job as waiting yet.",
        ms: CONFIRM_AFTER_MS,
      };
    case "wait":
      return {
        line: `${turn.taken} of ${cap} agent slots taken, ${turn.ahead} run(s) waiting ahead of this one.`,
        ms: CHECK_EVERY_MS * (turn.ahead + 1),
      };
  }
};

export const waitForASlot = async ({
  read,
  me,
  cap,
  clock,
  log,
}: {
  read: Read;
  me: ThisJob;
  cap: number;
  clock: Clock;
  log: (line: string) => void;
}): Promise<Outcome> => {
  const deadline = clock.now() + WAIT_AT_MOST_MINUTES * 60_000;
  let freeOnce = false;
  let unseenSince: number | null = null;
  const sleep = (ms: number) =>
    clock.sleep(Math.min(ms, Math.max(0, deadline - clock.now())));
  while (clock.now() < deadline) {
    const slots = await read();
    if ("failed" in slots) {
      freeOnce = false;
      log(`::warning::Could not count the agent runs: ${slots.failed}`);
      await sleep(CHECK_EVERY_MS);
      continue;
    }
    const turn = turnOf(slots, me, cap);
    unseenSince = turn.kind === "unseen" ? (unseenSince ?? clock.now()) : null;
    if (turn.kind === "start" && freeOnce) {
      log(`A slot is free (${cap} at most). The agent starts.`);
      return "start";
    }
    if (
      unseenSince !== null &&
      clock.now() - unseenSince >= UNSEEN_AT_MOST_MINUTES * 60_000
    ) {
      log(neverListed(me));
      return "unseen";
    }
    freeOnce = turn.kind === "start";
    const { line, ms } = pauseFor(turn, cap);
    log(line);
    await sleep(ms);
  }
  log(noSlotCameFree(cap));
  return "timed-out";
};
