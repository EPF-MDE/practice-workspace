import { spawnSync } from "node:child_process";
import { setTimeout as sleep } from "node:timers/promises";
import type { AgentProvider } from "@ai-hero/sandcastle";
import {
  type RunWithExtractionOptions,
  runWithExtraction,
} from "../shared/run-with-extraction";

export const FINISHED_SIGNAL = "<review-finished/>";

type Process = { pid: number; ppid: number; zombie: boolean; name: string };

const everyProcess = (): Process[] => {
  const ps = spawnSync("ps", ["-A", "-o", "pid=,ppid=,stat=,comm="], {
    encoding: "utf8",
  });
  return ps.stdout.split("\n").flatMap((line) => {
    const row = line.trim().match(/^(\d+)\s+(\d+)\s+(\S+)\s+(.*)$/);
    if (row === null || Number(row[1]) === ps.pid) return [];
    const [, pid, ppid, stat, command] = row;
    return [
      {
        pid: Number(pid),
        ppid: Number(ppid),
        zombie: stat.startsWith("Z"),
        name: command.split("/").at(-1) ?? command,
      },
    ];
  });
};

const livingProcesses = (): Process[] =>
  everyProcess().filter(({ zombie }) => !zombie);

const processesUnder = (root: number): Process[] => {
  const all = livingProcesses();
  const under: Process[] = [];
  const parents = new Set([root]);
  for (let grew = true; grew; ) {
    grew = false;
    for (const candidate of all) {
      if (parents.has(candidate.ppid) && !parents.has(candidate.pid)) {
        parents.add(candidate.pid);
        under.push(candidate);
        grew = true;
      }
    }
  }
  return under;
};

const kill = (pids: number[], signal: NodeJS.Signals) => {
  for (const pid of pids) {
    try {
      process.kill(pid, signal);
    } catch {}
  }
};

const waitUntilGone = async (pids: number[], ms: number): Promise<number[]> => {
  for (let waited = 0; ; waited += 100) {
    const living = new Set(livingProcesses().map(({ pid }) => pid));
    const left = pids.filter((pid) => living.has(pid));
    if (left.length === 0 || waited >= ms) return left;
    await sleep(100);
  }
};

const stop = async (processes: Process[]): Promise<void> => {
  const pids = processes.map(({ pid }) => pid);
  kill(pids, "SIGTERM");
  const stubborn = await waitUntilGone(pids, 5000);
  kill(stubborn, "SIGKILL");
  const left = await waitUntilGone(stubborn, 5000);
  if (left.length > 0) {
    throw new Error(`The agent's processes ${left.join(", ")} did not stop.`);
  }
};

type StreamEvent = ReturnType<AgentProvider["parseStreamLine"]>[number];

const lineType = (line: string): string | undefined => {
  try {
    const parsed: unknown = JSON.parse(line);
    return typeof parsed === "object" && parsed !== null && "type" in parsed
      ? String(parsed.type)
      : undefined;
  } catch {
    return undefined;
  }
};

const watchStream = (agent: AgentProvider) => {
  let resultReceived = false;
  let finishedLast = false;
  const see = (event: StreamEvent) => {
    if (event.type === "session_id") {
      resultReceived = false;
      finishedLast = false;
    } else if (event.type === "text" || event.type === "result") {
      const text = event.type === "text" ? event.text : event.result;
      finishedLast = text.trimEnd().endsWith(FINISHED_SIGNAL);
    } else if (event.type === "tool_call") {
      finishedLast = false;
    }
  };
  const watched: AgentProvider = {
    ...agent,
    parseStreamLine(line) {
      if (lineType(line) === "result") resultReceived = true;
      const events = agent.parseStreamLine(line);
      events.forEach(see);
      return events;
    },
  };
  return {
    agent: watched,
    finishedLast: () => finishedLast,
    resultReceived: () => resultReceived,
  };
};

const report = (
  why: string,
  resultReceived: boolean,
  processes: Process[]
): void => {
  const tree =
    processes.length === 0
      ? "none"
      : processes
          .map(({ pid, ppid, name }) => `${pid} ${name} (parent ${ppid})`)
          .join(", ");
  console.error(
    `${why} The \`result\` event was ${resultReceived ? "" : "not "}received. Processes still under this run: ${tree}.`
  );
};

export async function runReviewAgent<T>(
  options: Omit<RunWithExtractionOptions<T>, "completionSignal">
): Promise<{ output: T }> {
  const watch = watchStream(options.agent);
  try {
    return await runWithExtraction({
      ...options,
      agent: watch.agent,
      completionSignal: FINISHED_SIGNAL,
      beforeExtraction: async () => {
        const hanging = processesUnder(process.pid);
        if (hanging.length === 0) return;
        const finished = watch.finishedLast();
        report(
          finished
            ? "The agent printed that it had finished, then its process went silent without exiting: it is stopped, and its session extracted."
            : "The agent's process went silent without exiting, and the last thing it printed was not that it had finished.",
          watch.resultReceived(),
          hanging
        );
        await stop(hanging);
        if (!finished) {
          throw new Error(
            "The agent went silent before it said it had finished: it may have stopped mid-work."
          );
        }
      },
    });
  } catch (error) {
    const left = processesUnder(process.pid);
    report("The review's agent run broke.", watch.resultReceived(), left);
    await stop(left).catch((failure: unknown) => console.error(failure));
    throw error;
  }
}
