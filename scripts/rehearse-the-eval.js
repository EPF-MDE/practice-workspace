import { spawn } from "node:child_process";
import { randomBytes } from "node:crypto";
import { openSync } from "node:fs";
import { join, resolve } from "node:path";
import { createInterface } from "node:readline";
import { setTimeout as wait } from "node:timers/promises";
import { parseArgs } from "node:util";
import { INSTRUCTOR_GITHUB_ID } from "../frontend/instance.ts";
import { batchIn, delays, median } from "./rehearsal/figures.js";
import { students, writeTheGroup } from "./rehearsal/group.js";
import { openTheSession, reachTheFirstQuestion } from "./rehearsal/session.js";
import { buildFrontEnd, startInstance } from "./start-instance.js";

const backend = resolve(import.meta.dirname, "../backend");
const now = () => performance.now() / 1000;

const startTheCommand = (baseURL, key) => {
  const command = spawn(
    "uv",
    ["run", "--frozen", "python", "-m", "app", "propose-levels", baseURL],
    {
      cwd: backend,
      stdio: ["ignore", "pipe", "inherit"],
      env: { ...process.env, WORKSPACE_PROPOSALS_KEY: key },
    }
  );
  const batches = [];
  const connected = new Promise((done, fail) => {
    command.once("exit", () => fail(new Error("propose-levels stopped")));
    createInterface({ input: command.stdout }).on("line", (line) => {
      console.log(`  propose-levels | ${line}`);
      if (line.startsWith("Connected to")) done();
      const batch = batchIn(line, now());
      if (batch) batches.push(batch);
    });
  });
  return { command, batches, connected };
};

const sendTheAnswers = (sends, over) =>
  Promise.all(
    sends.map(async (send, index) => {
      await wait((index * over * 1000) / Math.max(sends.length - 1, 1));
      const sentAt = now();
      await send();
      return { ...students[index], sentAt };
    })
  );

const untilAllAreShown = async (session, command) => {
  const shown = new Map();
  while (shown.size < students.length) {
    if (command.exitCode !== null) throw new Error("propose-levels stopped");
    for (const { githubId, level } of await session.proposals())
      if (!shown.has(githubId)) shown.set(githubId, { level, shownAt: now() });
    await wait(1000);
  }
  return shown;
};

const seconds = (number) =>
  number === undefined ? "?" : `${number.toFixed(1)} s`;

const report = (answers, batches) => {
  const found = delays(answers, batches);
  console.log("\nEach answer, in the order shown:");
  console.table(
    found.map(({ name, level, total, waiting, claude, pace }) => ({
      Student: name,
      level,
      "sent to shown": seconds(total),
      waiting: seconds(waiting),
      Claude: seconds(claude),
      "3-second pace": seconds(pace),
    }))
  );
  console.log("Each batch:");
  console.table(
    batches.map(({ size, kept, seconds: took, tokensIn, tokensOut }) => ({
      answers: size,
      "Proposals kept": kept,
      Claude: `${took} s`,
      "tokens in": tokensIn,
      "tokens out": tokensOut,
    }))
  );
  const totals = found.map(({ total }) => total);
  console.log(
    `Sent to shown: median ${seconds(median(totals))}, longest ${seconds(Math.max(...totals))}`
  );
};

const rehearse = async ({ over, key, started }) => {
  const { folder, settings } = writeTheGroup();
  const { baseURL, server } = await startInstance(key, {
    settings: { ...settings, WORKSPACE_PROPOSALS_KEY: key },
    logs: openSync(join(folder, "instance.log"), "a"),
  });
  started.push(server);
  const session = await openTheSession(baseURL);
  const sends = await Promise.all(
    students.map((student) => reachTheFirstQuestion(baseURL, student))
  );
  const { command, batches, connected } = startTheCommand(baseURL, key);
  started.push(command);
  await connected;
  console.log(`Sending ${students.length} answers over ${over} s`);
  const sending = sendTheAnswers(sends, over);
  const [sent, shown] = await Promise.all([
    sending,
    untilAllAreShown(session, command),
  ]);
  report(
    sent.map((answer) => ({ ...answer, ...shown.get(answer.githubId) })),
    batches
  );
  console.log(`
The Instance is still running, and so is propose-levels. Read the Proposals at
${baseURL}/auth/login?github_id=${INSTRUCTOR_GITHUB_ID}
Its log is ${join(folder, "instance.log")}. Ctrl-C stops both.`);
};

const { values } = parseArgs({
  options: { over: { type: "string", default: "0" } },
});
const over = Number.parseFloat(values.over);
if (!(over >= 0)) throw new Error("--over takes a number of seconds");

const started = [];
const stop = () => {
  for (const program of started) program.kill();
};
for (const signal of ["SIGINT", "SIGTERM"]) process.once(signal, stop);
buildFrontEnd();
try {
  await rehearse({ over, key: randomBytes(32).toString("hex"), started });
} catch (failure) {
  stop();
  throw failure;
}
