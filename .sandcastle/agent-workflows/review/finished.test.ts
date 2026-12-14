import { spawnSync } from "node:child_process";
import {
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import * as sandcastle from "@ai-hero/sandcastle";
import { noSandbox } from "@ai-hero/sandcastle/sandboxes/no-sandbox";
import { afterEach, describe, expect, it, vi } from "vitest";
import { z } from "zod/v4";
import { git, writeExecutable } from "../shared/test-shell";
import { FINISHED_SIGNAL, runReviewAgent } from "./finished";

const SESSION = "session-1";

const init = { type: "system", subtype: "init", session_id: SESSION };
const says = (text: string) => ({
  type: "assistant",
  message: { content: [{ type: "text", text }] },
});
const runs = (command: string) => ({
  type: "assistant",
  message: {
    content: [{ type: "tool_use", id: "t1", name: "Bash", input: { command } }],
  },
});
const result = (text: string) => ({
  type: "result",
  subtype: "success",
  is_error: false,
  result: text,
});
const findings = result('<comments>{"found":1}</comments>');

type Part = { lines: object[]; hangs: boolean };
type Agent = { produce: Part; extract: Part };

const FAKE_CLAUDE = `#!/bin/bash
cat > /dev/null
alive() { [ -n "$1" ] && ps -o stat= -p "$1" 2>/dev/null | grep -qv Z; }
if [[ " $* " == *" --resume "* ]]; then
  echo "$*" > "$FAKE_DIR/resumed-with"
  if alive "$(cat "$FAKE_DIR/produce-pid")" || alive "$(cat "$FAKE_DIR/produce-child-pid" 2>/dev/null)"; then
    echo alive > "$FAKE_DIR/first-run-at-extraction"
  else
    echo gone > "$FAKE_DIR/first-run-at-extraction"
  fi
  part=extract
else
  mkdir -p "$FAKE_DIR/projects/repo"
  touch "$FAKE_DIR/projects/repo/${SESSION}.jsonl"
  part=produce
fi
echo $$ > "$FAKE_DIR/$part-pid"
cat "$FAKE_DIR/$part.jsonl"
if [ -e "$FAKE_DIR/$part.hangs" ]; then
  sleep 600 &
  echo $! > "$FAKE_DIR/$part-child-pid"
  wait
fi
`;

const alive = (pid: string) =>
  spawnSync("ps", ["-o", "stat=", "-p", pid], { encoding: "utf8" })
    .stdout.trim()
    .replace(/^Z.*/, "") !== "";

const PIDS = [
  "produce-pid",
  "produce-child-pid",
  "extract-pid",
  "extract-child-pid",
];
const dirs: string[] = [];

const killWhatIsLeft = (dir: string) => {
  for (const file of PIDS.map((name) => join(dir, name)).filter(existsSync)) {
    try {
      process.kill(Number(readFileSync(file, "utf8")), "SIGKILL");
    } catch {}
  }
};

afterEach(() => {
  vi.restoreAllMocks();
  dirs.splice(0).forEach(killWhatIsLeft);
});

const fakeClaudeIn = (agent: Agent): string => {
  const dir = mkdtempSync(join(tmpdir(), "review-finished-"));
  dirs.push(dir);
  mkdirSync(join(dir, "repo"));
  git(join(dir, "repo"), "init", "-q", "-b", "main");
  git(
    join(dir, "repo"),
    "commit",
    "-q",
    "--allow-empty",
    "-m",
    "the pull request"
  );
  writeExecutable(join(dir, "claude"), FAKE_CLAUDE);
  for (const part of ["produce", "extract"] as const) {
    writeFileSync(
      join(dir, `${part}.jsonl`),
      agent[part].lines.map((line) => JSON.stringify(line)).join("\n") + "\n"
    );
    if (agent[part].hangs) writeFileSync(join(dir, `${part}.hangs`), "");
  }
  return dir;
};

const review = async (agent: Agent) => {
  const dir = fakeClaudeIn(agent);
  const logged = vi.spyOn(console, "error");
  const run = runReviewAgent({
    name: "review",
    agent: sandcastle.claudeCode("fake", {
      env: { PATH: `${dir}:${process.env.PATH}`, FAKE_DIR: dir },
      sessionStorage: { hostProjectsDir: join(dir, "projects") },
    }),
    sandbox: noSandbox(),
    cwd: join(dir, "repo"),
    logging: { type: "stdout" },
    prompt: "Review the pull request.",
    idleTimeoutSeconds: 3,
    completionTimeoutSeconds: 1,
    output: sandcastle.Output.object({
      tag: "comments",
      schema: z.object({ found: z.number() }),
    }),
    extractionPrompt: "Reply with one <comments> block.",
    maxRetries: 0,
  });
  const read = (file: string) =>
    existsSync(join(dir, file))
      ? readFileSync(join(dir, file), "utf8").trim()
      : undefined;
  const firstRun = () =>
    [read("produce-pid"), read("produce-child-pid")].filter(
      (pid): pid is string => pid !== undefined
    );
  return {
    run,
    resumedWith: () => read("resumed-with"),
    firstRunAtExtraction: () => read("first-run-at-extraction"),
    firstRunStillAlive: () => firstRun().filter(alive),
    log: () => logged.mock.calls.flat().map(String).join("\n"),
    firstRun,
  };
};

const finishedThenHangs: Part = {
  lines: [
    init,
    says("Running the check."),
    runs("npm run check"),
    says(`The verdict is in /tmp/review-verdict.md.\n\n${FINISHED_SIGNAL}`),
  ],
  hangs: true,
};
const extracts: Part = { lines: [init, findings], hangs: false };

describe("a review whose agent said it finished, then whose process hung", () => {
  it("extracts the findings from the same session, once the first run's processes are gone", async () => {
    const agent = await review({
      produce: finishedThenHangs,
      extract: extracts,
    });

    await expect(agent.run).resolves.toMatchObject({ output: { found: 1 } });
    expect(agent.resumedWith()).toContain(`--resume ${SESSION}`);
    expect(agent.firstRunAtExtraction()).toBe("gone");
    expect(agent.firstRunStillAlive()).toEqual([]);
  }, 30_000);

  it("logs whether the result event came, and the processes it stopped", async () => {
    const agent = await review({
      produce: finishedThenHangs,
      extract: extracts,
    });

    await agent.run;
    expect(agent.log()).toContain("`result` event was not received");
    for (const pid of agent.firstRun()) expect(agent.log()).toContain(pid);
  }, 30_000);

  it("logs that the result event came, when it came before the hang", async () => {
    const last = `The verdict is in /tmp/review-verdict.md.\n\n${FINISHED_SIGNAL}`;
    const agent = await review({
      produce: { lines: [init, says(last), result(last)], hangs: true },
      extract: extracts,
    });

    await expect(agent.run).resolves.toMatchObject({ output: { found: 1 } });
    expect(agent.log()).toContain("`result` event was received");
    expect(agent.firstRunStillAlive()).toEqual([]);
  }, 30_000);

  it.each<[string, Part]>([
    ["hangs", { lines: [init], hangs: true }],
    [
      "answers with no findings",
      { lines: [init, result("No block.")], hangs: false },
    ],
  ])(
    "breaks when the extraction %s",
    async (_case, extract) => {
      const agent = await review({ produce: finishedThenHangs, extract });

      await expect(agent.run).rejects.toThrow();
      expect(agent.resumedWith()).toContain(`--resume ${SESSION}`);
      expect(agent.firstRunStillAlive()).toEqual([]);
    },
    30_000
  );
});

describe("a review whose agent went silent before it said it finished", () => {
  it.each<[string, object[]]>([
    [
      "in the middle of its work",
      [init, says("Running the check."), runs("npm run check")],
    ],
    [
      "after it wrote its verdict",
      [init, says("The verdict is in /tmp/review-verdict.md.")],
    ],
    [
      "after it named the signal too early",
      [
        init,
        says(`I will end with ${FINISHED_SIGNAL}.`),
        runs("npm run check"),
      ],
    ],
  ])(
    "breaks %s, with no extraction, and logs its processes",
    async (_case, lines) => {
      const agent = await review({
        produce: { lines, hangs: true },
        extract: extracts,
      });

      await expect(agent.run).rejects.toThrow();
      expect(agent.resumedWith()).toBeUndefined();
      expect(agent.log()).toContain("`result` event was not received");
      for (const pid of agent.firstRun()) expect(agent.log()).toContain(pid);
      expect(agent.firstRunStillAlive()).toEqual([]);
    },
    30_000
  );
});

describe("a review whose agent's process exited", () => {
  it("extracts as before, whether or not it printed the signal", async () => {
    for (const last of [`Done.\n${FINISHED_SIGNAL}`, "Done."]) {
      const agent = await review({
        produce: { lines: [init, says(last), result(last)], hangs: false },
        extract: extracts,
      });

      await expect(agent.run).resolves.toMatchObject({ output: { found: 1 } });
    }
  }, 30_000);
});
