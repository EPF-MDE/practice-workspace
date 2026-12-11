import { describe, expect, it } from "vitest";
import { DEFAULT_AGENT_SLOTS, slotsOf, SLOT_STEP } from "./slots";
import {
  type Clock,
  UNSEEN_AT_MOST_MINUTES,
  WAIT_AT_MOST_MINUTES,
  waitForASlot,
} from "./wait-for-a-slot";

type Job = {
  id: number;
  runner: string;
  gate: "queued" | "waiting" | "passed" | "failed";
  since?: string;
  status?: string;
};

const STEP_OF: Record<
  Job["gate"],
  { status: string; conclusion: string | null }
> = {
  queued: { status: "queued", conclusion: null },
  waiting: { status: "in_progress", conclusion: null },
  passed: { status: "completed", conclusion: "success" },
  failed: { status: "completed", conclusion: "failure" },
};

const page = (run: number, jobs: Job[]) => ({
  jobs: jobs.map(({ id, runner, gate, since, status }) => ({
    id,
    run_id: run,
    status: status ?? "in_progress",
    runner_name: runner,
    steps: [
      { name: "Checkout", status: "completed", conclusion: "success" },
      {
        name: SLOT_STEP,
        ...STEP_OF[gate],
        started_at:
          gate === "queued" ? null : (since ?? "2026-11-26T17:09:00Z"),
      },
    ],
  })),
});

const fakeClock = (): Clock & { slept: number[] } => {
  let now = 0;
  const slept: number[] = [];
  return {
    slept,
    now: () => now,
    sleep: async (ms) => {
      slept.push(ms);
      now += ms;
    },
  };
};

const waits = (
  answers: ReturnType<typeof page>[][],
  me = { run: 1, runner: "runner-1" },
  cap = DEFAULT_AGENT_SLOTS
) => {
  const clock = fakeClock();
  const lines: string[] = [];
  let asked = 0;
  const outcome = waitForASlot({
    read: async () =>
      slotsOf(answers[Math.min(asked++, answers.length - 1)] ?? []),
    me,
    cap,
    clock,
    log: (line) => lines.push(line),
  });
  return { outcome, clock, lines, asked: () => asked };
};

const me = (gate: Job["gate"] = "waiting", since?: string) =>
  page(1, [{ id: 10, runner: "runner-1", gate, since }]);

describe("waiting for an agent slot: taking one", () => {
  it("starts when a slot is free on two checks in a row", async () => {
    const { outcome, asked } = waits([[me()]]);

    expect(await outcome).toBe("start");
    expect(asked()).toBe(2);
  });

  it("waits while every slot is taken, and starts once one frees up", async () => {
    const busy = [
      page(2, [{ id: 20, runner: "a", gate: "passed" }]),
      page(3, [{ id: 30, runner: "b", gate: "passed" }]),
      me(),
    ];
    const freed = [page(2, [{ id: 20, runner: "a", gate: "passed" }]), me()];
    const { outcome, asked } = waits([busy, busy, busy, freed]);

    expect(await outcome).toBe("start");
    expect(asked()).toBe(5);
  });

  it("lets the run that started waiting first go first", async () => {
    const taken = page(2, [{ id: 20, runner: "a", gate: "passed" }]);
    const earlier = page(3, [
      { id: 30, runner: "b", gate: "waiting", since: "2026-11-26T17:08:00Z" },
    ]);
    const later = page(3, [
      { id: 30, runner: "b", gate: "waiting", since: "2026-11-26T17:10:00Z" },
    ]);

    const behind = waits([
      [taken, earlier, me("waiting", "2026-11-26T17:09:00Z")],
    ]);
    const first = waits([
      [taken, later, me("waiting", "2026-11-26T17:09:00Z")],
    ]);

    expect(await first.outcome).toBe("start");
    expect(await behind.outcome).toBe("timed-out");
  });
});

const fiveAtOnce = (cap: number) => {
  const runners = [1, 2, 3, 4, 5];
  const all = runners.map((n) =>
    page(n, [
      {
        id: n,
        runner: `runner-${n}`,
        gate: "waiting",
        since: "2026-11-26T17:09:00Z",
      },
    ])
  );
  return Promise.all(
    runners.map(
      (n) => waits([all], { run: n, runner: `runner-${n}` }, cap).outcome
    )
  );
};

describe("waiting for an agent slot: counting them", () => {
  it(`does not let five runs waiting at once start more than ${DEFAULT_AGENT_SLOTS}`, async () => {
    expect(await fiveAtOnce(DEFAULT_AGENT_SLOTS)).toEqual([
      "start",
      "start",
      "timed-out",
      "timed-out",
      "timed-out",
    ]);
  });

  it("does not count a slot taken by a finished job, or one whose wait failed", async () => {
    const { outcome } = waits([
      [
        page(2, [{ id: 20, runner: "a", gate: "passed", status: "completed" }]),
        page(3, [{ id: 30, runner: "b", gate: "failed" }]),
        page(4, [{ id: 40, runner: "c", gate: "passed" }]),
        me(),
      ],
    ]);

    expect(await outcome).toBe("start");
  });

  it("waits until GitHub lists it as waiting before it takes a slot", async () => {
    const { outcome, asked } = waits([[me("queued")], [me("queued")], [me()]]);

    expect(await outcome).toBe("start");
    expect(asked()).toBe(4);
  });
});

describe("waiting for an agent slot: under the cap the repository sets", () => {
  it("lets a third run start while two hold slots when the cap is 3", async () => {
    expect(await fiveAtOnce(3)).toEqual([
      "start",
      "start",
      "start",
      "timed-out",
      "timed-out",
    ]);
  });

  it("names the cap it uses in its log lines", async () => {
    const full = [
      page(2, [
        { id: 20, runner: "a", gate: "passed" },
        { id: 21, runner: "b", gate: "passed" },
        { id: 22, runner: "c", gate: "passed" },
      ]),
      me(),
    ];
    const { outcome, lines } = waits([full], undefined, 3);
    await outcome;

    expect(lines[0]).toMatch(/\b3 of 3 agent slots taken/);
  });
});

describe("waiting for an agent slot: in line", () => {
  it("checks less often the further back in line it waits", async () => {
    const queue = (ahead: number) => [
      page(2, [{ id: 20, runner: "a", gate: "passed" }]),
      page(3, [{ id: 30, runner: "b", gate: "passed" }]),
      ...Array.from({ length: ahead }, (_, n) =>
        page(4 + n, [
          {
            id: 40 + n,
            runner: `ahead-${n}`,
            gate: "waiting" as const,
            since: "2026-11-26T17:08:00Z",
          },
        ])
      ),
      me(),
    ];
    const { outcome, clock } = waits([queue(2), queue(1), queue(0), []]);
    await outcome;

    expect(clock.slept.slice(0, 3)).toEqual([180_000, 120_000, 60_000]);
  });
});

describe("waiting for an agent slot: when GitHub is slow", () => {
  it("keeps waiting when GitHub does not answer", async () => {
    const clock = fakeClock();
    const lines: string[] = [];
    let asked = 0;
    const outcome = await waitForASlot({
      read: async () =>
        asked++ === 0 ? { failed: "GET answered 502" } : slotsOf([me()]),
      me: { run: 1, runner: "runner-1" },
      cap: DEFAULT_AGENT_SLOTS,
      clock,
      log: (line) => lines.push(line),
    });

    expect(outcome).toBe("start");
    expect(lines[0]).toMatch(/^::warning::.*GET answered 502/);
  });
});

describe("waiting for an agent slot: its deadline", () => {
  it("gives up, saying so, when no slot frees up in time", async () => {
    const full = [
      page(2, [
        { id: 20, runner: "a", gate: "passed" },
        { id: 21, runner: "b", gate: "passed" },
      ]),
      me(),
    ];
    const { outcome, clock, lines } = waits([full]);

    expect(await outcome).toBe("timed-out");
    expect(clock.now()).toBeGreaterThanOrEqual(WAIT_AT_MOST_MINUTES * 60_000);
    expect(lines.at(-1)).toMatch(/^::error::/);
  });

  it("gives up at the deadline, however far back in line it waits", async () => {
    const queue = [
      page(2, [
        { id: 20, runner: "a", gate: "passed" },
        { id: 21, runner: "b", gate: "passed" },
      ]),
      ...Array.from({ length: 7 }, (_, n) =>
        page(3 + n, [
          {
            id: 30 + n,
            runner: `ahead-${n}`,
            gate: "waiting" as const,
            since: "2026-11-26T17:08:00Z",
          },
        ])
      ),
      me(),
    ];
    const { outcome, clock } = waits([queue]);

    expect(await outcome).toBe("timed-out");
    expect(clock.now()).toBe(WAIT_AT_MOST_MINUTES * 60_000);
  });
});

describe("waiting for an agent slot: when GitHub never lists it", () => {
  it(`gives up after ${UNSEEN_AT_MOST_MINUTES} minutes unseen, saying why`, async () => {
    const { outcome, clock, lines } = waits([[]]);

    expect(await outcome).toBe("unseen");
    expect(clock.now()).toBeGreaterThanOrEqual(UNSEEN_AT_MOST_MINUTES * 60_000);
    expect(clock.now()).toBeLessThan((UNSEEN_AT_MOST_MINUTES + 1) * 60_000);
    expect(lines.at(-1)).toMatch(/^::error::/);
  });

  it("counts the minutes unseen afresh once GitHub has listed it", async () => {
    const checksWithinTheBound = (UNSEEN_AT_MOST_MINUTES * 60) / 15;
    const unseen = Array.from({ length: checksWithinTheBound }, () => []);
    const { outcome } = waits([...unseen, [me()], ...unseen, [me()]]);

    expect(await outcome).toBe("start");
  });
});
