import { type SpawnSyncReturns, spawnSync } from "node:child_process";
import {
  cpSync,
  existsSync,
  mkdtempSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { everyJob } from "../shared/step-script";
import { SLOT_STEP } from "./slots";

const MAIN = ".main-agent-slot";
const CHECKOUT = "Check out main's agent slot wait";
const WAIT = `trap 'rm -rf ${MAIN}' EXIT
npx tsx ${MAIN}/.sandcastle/agent-workflows/agent-slot/wait.ts
`;

const ROOT = join(import.meta.dirname, "../../..");

const agentJobs = everyJob()
  .map(({ where, steps }) => ({
    where,
    steps,
    agent: steps.findIndex(
      ({ env }) => env !== undefined && "CLAUDE_CODE_OAUTH_TOKEN" in env
    ),
  }))
  .filter(({ agent }) => agent !== -1);

describe("every agent job waits for an agent slot", () => {
  it("finds the agent jobs", () => {
    expect(agentJobs.length).toBeGreaterThanOrEqual(6);
  });

  it.each(agentJobs)(
    "$where waits, under the step name the slots count, before its agent",
    ({ steps, agent }) => {
      const wait = steps.findIndex(({ name }) => name === SLOT_STEP);

      expect(wait).toBeGreaterThan(-1);
      expect(wait).toBeLessThan(agent);
      expect(steps[wait]?.env?.["AGENT_SLOTS"]).toBe("${{ vars.AGENT_SLOTS }}");
    }
  );

  it.each(agentJobs)(
    "$where runs the wait from main's code, checked out just before it, never from its own tree",
    ({ steps }) => {
      const wait = steps.findIndex(({ name }) => name === SLOT_STEP);
      const checkout = steps[wait - 1];

      expect(steps[wait]?.run).toBe(WAIT);
      expect(checkout?.name).toBe(CHECKOUT);
      expect(checkout?.uses).toMatch(/^actions\/checkout@/);
      expect(checkout?.with).toMatchObject({
        ref: "main",
        path: MAIN,
        "persist-credentials": false,
      });
      expect(checkout?.if).toBe(steps[wait]?.if);
    }
  );
});

describe("no workflow runs the slot wait from its own tree", () => {
  const runs = everyJob().flatMap(({ where, steps }) =>
    steps.flatMap(({ name, run }) =>
      run === undefined ? [] : [{ where: `${where}, step ${name}`, run }]
    )
  );

  it("finds every wait", () => {
    expect(
      runs.filter(({ run }) => run === WAIT).length
    ).toBeGreaterThanOrEqual(6);
  });

  it.each(runs)("$where runs no agent-slot code but main's", ({ run }) => {
    expect(
      run.replaceAll(`${MAIN}/.sandcastle/agent-workflows/agent-slot/`, "")
    ).not.toContain("agent-workflows/agent-slot/");
  });
});

describe("the wait, in a tree a rebase left with conflict markers in slots.ts (#213)", () => {
  let tree = "";
  let result: SpawnSyncReturns<string>;
  let fromOwnTree: SpawnSyncReturns<string>;

  beforeAll(() => {
    tree = mkdtempSync(join(tmpdir(), "agent-slot-conflict-"));
    symlinkSync(join(ROOT, "node_modules"), join(tree, "node_modules"));
    for (const copy of [tree, join(tree, MAIN)]) {
      for (const path of [
        ".sandcastle/agent-workflows",
        "package.json",
        "tsconfig.json",
      ]) {
        cpSync(join(ROOT, path), join(copy, path), { recursive: true });
      }
    }
    writeFileSync(
      join(tree, ".sandcastle/agent-workflows/agent-slot/slots.ts"),
      "<<<<<<< HEAD\nexport const SLOT_STEP = 1;\n=======\nexport const SLOT_STEP = 2;\n>>>>>>> theirs\n"
    );
    result = run(WAIT);
    fromOwnTree = run(
      "npx tsx .sandcastle/agent-workflows/agent-slot/wait.ts\n"
    );
  });

  const run = (script: string): SpawnSyncReturns<string> => {
    const { GH_REPO: _, ...env } = process.env;
    return spawnSync("bash", ["-e", "-c", script], {
      cwd: tree,
      encoding: "utf8",
      env,
    });
  };

  afterAll(() => {
    rmSync(tree, { recursive: true, force: true });
  });

  it("dies on the conflict markers when run from the job's own tree", () => {
    expect(fromOwnTree.stderr).toContain('Unexpected "<<"');
  });

  it("loads main's code, not the conflict markers", () => {
    expect(result.stderr).not.toContain('Unexpected "<<"');
    expect(result.stderr).toContain("Missing required env var: GH_REPO");
  });

  it("leaves no copy of main's code in the tree for the agent", () => {
    expect(existsSync(join(tree, MAIN))).toBe(false);
  });
});
