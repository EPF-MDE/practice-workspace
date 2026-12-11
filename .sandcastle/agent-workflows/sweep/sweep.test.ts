import { describe, expect, it } from "vitest";
import { SLOT_STEP } from "../agent-slot/slots";
import type { RunWithJobs } from "./runs";
import type { Item } from "./stuck";
import { type Get, sweep } from "./sweep";

const NOW = new Date("2026-12-11T12:00:00Z");
const minutesAgo = (minutes: number): string =>
  new Date(NOW.getTime() - minutes * 60_000).toISOString();

const LABELLED = 60;

const pullRequest = (number: number, labels: string[] = []): Item => ({
  number,
  kind: "pull request",
  open: true,
  labels: ["agent:in-progress", ...labels],
  labelledAt: minutesAgo(LABELLED),
});

const issue = (number: number): Item => ({
  ...pullRequest(number),
  kind: "issue",
});

type Status = "queued" | "pending" | "in_progress" | "completed";

type RunGiven = {
  id: number;
  status: Status;
  conclusion?: string;
  endedMinutesAgo?: number;
};

const run = (
  file: string,
  title: string,
  { id, status, conclusion = "failure", endedMinutesAgo = 30 }: RunGiven
): RunWithJobs => ({
  id,
  path: `.github/workflows/${file}`,
  display_title: title,
  status,
  conclusion: status === "completed" ? conclusion : null,
  html_url: `https://github.com/o/r/actions/runs/${id}`,
  run_started_at: minutesAgo(LABELLED + 1),
  created_at: minutesAgo(LABELLED + 1),
  updated_at: minutesAgo(status === "completed" ? endedMinutesAgo : 0),
});

const review = (pr: number, given: RunGiven) =>
  run("agent-review.yml", `agent:review on #${pr}: A title`, given);

const rebaseJob = (pr: number, status: Status, endedMinutesAgo = 30) => ({
  id: pr * 100,
  name: `rebase (${pr})`,
  status,
  conclusion: status === "completed" ? "failure" : null,
  started_at: minutesAgo(LABELLED + 1),
  completed_at: status === "completed" ? minutesAgo(endedMinutesAgo) : null,
});

const github = (listed: RunWithJobs[], byId: RunWithJobs[] = listed): Get => {
  const find = (runs: RunWithJobs[], id: number) =>
    runs.find((each) => each.id === id);
  return async (path) => {
    const list = /^actions\/workflows\/([^/]+)\/runs\?/.exec(path);
    if (list) {
      return {
        workflow_runs: listed.filter(({ path }) => path.endsWith(list[1])),
      };
    }
    const id = Number(/^actions\/runs\/(\d+)/.exec(path)?.[1]);
    const truth = find(byId, id) ?? find(listed, id);
    return path.includes("/jobs") ? { jobs: truth?.jobs ?? [] } : truth;
  };
};

const verdictOn = async (item: Item, get: Get) => {
  const [outcome] = await sweep(get, [item], NOW);
  return outcome;
};

const kindOn = async (item: Item, get: Get) =>
  (await verdictOn(item, get))?.verdict.kind;

describe("the sweep marks stuck an agent:in-progress no run is left to finish", () => {
  it.each(["failure", "success"])(
    "when its only run ended (%s) past the grace period, and names that run",
    async (conclusion) => {
      const get = github([
        review(7, { id: 1, status: "completed", conclusion }),
      ]);

      expect((await verdictOn(pullRequest(7), get))?.verdict).toMatchObject({
        kind: "stuck",
        died: { run: 1, conclusion, trigger: "agent:review" },
      });
    }
  );

  it("when no run is found and the label is older than the grace period", async () => {
    expect((await verdictOn(issue(9), github([])))?.verdict).toEqual({
      kind: "stuck",
      died: null,
    });
  });

  it("and comments once: an item already agent:blocked only loses agent:in-progress", async () => {
    const get = github([review(7, { id: 1, status: "completed" })]);

    expect(
      await verdictOn(pullRequest(7, ["agent:blocked"]), get)
    ).toMatchObject({
      verdict: { kind: "stuck" },
      comment: null,
    });
  });

  it("but touches no item without agent:in-progress", async () => {
    const item = { ...pullRequest(7), labels: ["agent:blocked"] };
    const get = github([review(7, { id: 1, status: "completed" })]);

    expect(await sweep(get, [item], NOW)).toEqual([]);
  });
});

describe("the sweep leaves an item alone", () => {
  it("while its run waits for an agent slot, even after 3 hours", async () => {
    const waiting = {
      ...review(7, { id: 1, status: "in_progress" }),
      run_started_at: minutesAgo(200),
      jobs: [
        {
          id: 10,
          name: "review",
          status: "in_progress",
          steps: [{ name: SLOT_STEP, status: "in_progress" }],
          started_at: minutesAgo(200),
        },
      ],
    };
    const item = { ...pullRequest(7), labelledAt: minutesAgo(199) };

    expect(await kindOn(item, github([waiting]))).toBe("leave");
  });

  it.each<Status>(["queued", "pending"])(
    "while a run is %s, such as a second review waiting on its concurrency group",
    async (status) => {
      const get = github([
        review(7, { id: 1, status: "completed" }),
        { ...review(7, { id: 2, status }), run_started_at: null },
      ]);

      expect(await kindOn(pullRequest(7), get)).toBe("leave");
    }
  );

  it("when its run ended within the grace period", async () => {
    const get = github([
      review(7, { id: 1, status: "completed", endedMinutesAgo: 5 }),
    ]);

    expect(await kindOn(pullRequest(7), get)).toBe("leave");
  });

  it("when its latest run, listed as ended, is still in progress read by its id", async () => {
    const get = github(
      [review(7, { id: 1, status: "completed" })],
      [review(7, { id: 1, status: "in_progress" })]
    );

    expect(await kindOn(pullRequest(7), get)).toBe("leave");
  });

  it("while an explore batch is running, for every issue", async () => {
    const explore = run("agent-explore.yml", "agent:explore on #3: Other", {
      id: 1,
      status: "in_progress",
    });

    expect(await kindOn(issue(9), github([explore]))).toBe("leave");
  });
});

describe("the sweep ties each run to its item", () => {
  it("judges each pull request of a rebase run on its own job", async () => {
    const rebase = {
      ...run("agent-rebase.yml", "Agent — Rebase", {
        id: 1,
        status: "in_progress",
      }),
      jobs: [rebaseJob(7, "in_progress"), rebaseJob(8, "completed")],
    };

    const outcomes = await sweep(
      github([rebase]),
      [pullRequest(7), pullRequest(8)],
      NOW
    );

    expect(outcomes.map(({ number, verdict }) => [number, verdict])).toEqual([
      [7, expect.objectContaining({ kind: "leave" })],
      [
        8,
        expect.objectContaining({
          kind: "stuck",
          died: expect.objectContaining({ run: 1, trigger: "agent:rebase" }),
        }),
      ],
    ]);
  });

  it("does not take a run another label started on the item for the one that had it", async () => {
    const get = github([
      review(7, { id: 1, status: "completed" }),
      run("agent-review.yml", "agent:in-progress on #7: A title", {
        id: 2,
        status: "in_progress",
      }),
    ]);

    expect((await verdictOn(pullRequest(7), get))?.verdict).toMatchObject({
      kind: "stuck",
      died: { run: 1 },
    });
  });
});
