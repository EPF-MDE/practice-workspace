#!/usr/bin/env node
import { execFileSync, spawnSync } from "node:child_process";
import {
  existsSync,
  mkdirSync,
  openSync,
  readdirSync,
  readFileSync,
  rmSync,
  statSync,
  writeFileSync,
} from "node:fs";
import { join, relative, resolve } from "node:path";
import { setTimeout as wait } from "node:timers/promises";
import { drawChainWith } from "../../../../frontend/tests/helpers/draw.ts";
import { staleBuild } from "../../../../scripts/stale-build.ts";
import {
  buildFrontEnd,
  startInstance,
} from "../../../../scripts/start-instance.js";
import { pasteInFocusedField } from "./paste.js";

const root = resolve(import.meta.dirname, "../../../..");
const frontend = join(root, "frontend");
const USAGE = `Usage: node .claude/skills/verify-practice-workspace/scripts/verify.js <command> <run> ...

  start  <run> [SETTING=value ...]        build if stale, start an Instance on a free port
  doctor <run>                            read-only: is this Instance worth driving?
  as     <run> <github id> <args ...>     agent-browser, in that person's own browser
                                          (a path such as /eval is opened on the Instance)
  signin <run> <github id>                sign in through the fake GitHub sign-in
  click  <run> <github id> <scope> <role> <name>   a real click on the one element of that
                                          role and accessible name inside a CSS scope
  paste  <run> <github id> <label> <text>  a real paste into the field of that label
  draw   <run> <github id> <step> <label ...>   draw a chain of boxes on a Step's canvas
  shoot  <run> <github id> <name>         save <name>.png and <name>.txt as evidence
  stop   <run>                            stop the Instance and its browsers, keep the evidence`;

const fail = (message) => {
  console.error(message);
  process.exit(1);
};

const [command, run, ...rest] = process.argv.slice(2);
if (!command || !/^[a-z0-9][a-z0-9-]*$/.test(run ?? "")) fail(USAGE);

const evidence = join(root, "screenshots", "verify", run);
const scratch = join(evidence, ".instance");
const people = join(scratch, "people");
const stateFile = join(scratch, "state.json");

const readState = () =>
  existsSync(stateFile)
    ? JSON.parse(readFileSync(stateFile, "utf8"))
    : fail(`No Instance runs as "${run}" in this checkout: start it first.`);
const writeState = (state) =>
  writeFileSync(stateFile, JSON.stringify(state, null, 2));

const quiet = (program, args) =>
  spawnSync(program, args, { cwd: root, encoding: "utf8" }).stdout.trim();
const alive = (pid) => {
  try {
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
};
const isOurs = ({ pid, pidStarted }) =>
  alive(pid) && quiet("ps", ["-o", "lstart=", "-p", String(pid)]) === pidStarted;
const listeners = (port) =>
  quiet("lsof", ["-nP", "-t", `-iTCP:${port}`, "-sTCP:LISTEN"])
    .split("\n")
    .filter(Boolean)
    .map(Number);
const descendsFrom = (pid, ancestor) => {
  for (let at = pid; at > 1; ) {
    if (at === ancestor) return true;
    at = Number(quiet("ps", ["-o", "ppid=", "-p", String(at)]));
  }
  return false;
};

const sessionOf = (state, person) => `${state.session}-${person}`;
const browser = (state, person, args, stdio = "pipe") => {
  const known = join(people, person);
  if (!existsSync(known)) {
    writeFileSync(known, "");
    agentBrowser(state, person, ["set", "viewport", "1280", "860"], "pipe");
  }
  return agentBrowser(state, person, args, stdio);
};
const agentBrowser = (state, person, args, stdio) =>
  spawnSync(
    join(root, "node_modules/.bin/agent-browser"),
    ["--session", sessionOf(state, person), ...args],
    {
      cwd: root,
      encoding: "utf8",
      stdio: ["inherit", stdio, "inherit"],
      env: { AGENT_BROWSER_DEFAULT_TIMEOUT: "10000", ...process.env },
    }
  );
const browserOrFail = (state, person, args) => {
  const { status, stdout } = browser(state, person, args);
  if (status !== 0) fail(`agent-browser ${args.join(" ")} failed\n${stdout}`);
  return stdout;
};

const start = async () => {
  if (existsSync(stateFile))
    fail(`"${run}" is already started: doctor it, stop it, or take another name.`);
  for (const dir of ["node_modules", "frontend/node_modules", "backend/.venv"])
    if (!existsSync(join(root, dir))) fail(`${dir} is missing: npm run setup`);
  const settings = Object.fromEntries(
    rest.map((pair) => {
      const at = pair.indexOf("=");
      return at > 0
        ? [pair.slice(0, at), pair.slice(at + 1)]
        : fail(`Not SETTING=value: ${pair}`);
    })
  );
  if (staleBuild(frontend)) buildFrontEnd();
  mkdirSync(people, { recursive: true });
  const log = join(evidence, "instance.log");
  try {
    const { baseURL, server } = await startInstance(`verify-${run}`, {
      settings,
      logs: openSync(log, "w"),
    });
    writeState({
      baseURL,
      pid: server.pid,
      pidStarted: quiet("ps", ["-o", "lstart=", "-p", String(server.pid)]),
      startedAt: Date.now(),
      commit: quiet("git", ["rev-parse", "--short", "HEAD"]),
      session: `verify-${run}-${server.pid}`,
    });
    console.log(`ready    ${baseURL}\nevidence ${relative(root, evidence)}`);
    process.exit(0);
  } catch (failure) {
    rmSync(scratch, { recursive: true, force: true });
    fail(`${failure.message}: read ${relative(root, log)}`);
  }
};

const changedSince = (time) =>
  ["backend/app", "demo-course"]
    .flatMap((folder) =>
      readdirSync(join(root, folder), { recursive: true }).map((name) =>
        join(folder, name)
      )
    )
    .filter((name) => !name.includes("__pycache__"))
    .filter((name) => statSync(join(root, name)).isFile())
    .find((name) => statSync(join(root, name)).mtimeMs > time);

const signsIn = async (baseURL) => {
  const cookies = new Map();
  let url = `${baseURL}/auth/login?github_id=1001`;
  for (let hop = 0; url && hop < 5; hop++) {
    const answer = await fetch(url, {
      redirect: "manual",
      headers: { cookie: [...cookies].map((pair) => pair.join("=")).join("; ") },
    });
    for (const set of answer.headers.getSetCookie()) {
      const [name, ...value] = set.split(";")[0].split("=");
      cookies.set(name, value.join("="));
    }
    const next = answer.headers.get("location");
    url = next && new URL(next, url).href;
  }
  const me = await fetch(`${baseURL}/api/me`, {
    headers: { cookie: [...cookies].map((pair) => pair.join("=")).join("; ") },
  });
  return me.ok && (await me.text()).includes("Ada Lovelace");
};

const doctor = async () => {
  const state = readState();
  const { baseURL, pid } = state;
  const port = new URL(baseURL).port;
  const answers = async (check) => {
    try {
      return await check();
    } catch {
      return false;
    }
  };
  const holders = listeners(port);
  const newer = changedSince(state.startedAt);
  const stale = staleBuild(frontend);
  const commit = quiet("git", ["rev-parse", "--short", "HEAD"]);
  const checks = [
    [`process ${pid} is the one this run started`, isOurs(state)],
    [
      `port ${port} is held by it alone`,
      holders.length > 0 && holders.every((held) => descendsFrom(held, pid)),
    ],
    [
      "GET /api/health answers ok",
      await answers(async () => (await fetch(`${baseURL}/api/health`)).ok),
    ],
    [`it runs this checkout's commit, ${commit}`, commit === state.commit],
    [
      `its back end and Demo course are as on disk${newer ? `: ${newer} changed since` : ""}`,
      !newer,
    ],
    [`the front end's build is current${stale ? `: ${stale}` : ""}`, !stale],
    ["the fake sign-in lets Ada Lovelace in", await answers(() => signsIn(baseURL))],
  ];
  for (const [name, ok] of checks) console.log(`${ok ? "✔" : "✖"} ${name}`);
  if (checks.some(([, ok]) => !ok))
    fail("Do not drive it: stop this run and start it again.");
  console.log(baseURL);
};

const as = () => {
  const [person, ...args] = rest;
  const state = readState();
  const opens = ["open", "goto", "navigate"].includes(args[0]);
  const resolved = args.map((arg, index) =>
    opens && index > 0 && arg.startsWith("/") ? `${state.baseURL}${arg}` : arg
  );
  process.exit(browser(state, person, resolved, "inherit").status ?? 1);
};

const signin = () => {
  const [person] = rest;
  const state = readState();
  console.log(
    browserOrFail(state, person, [
      "open",
      `${state.baseURL}/auth/login?github_id=${person}`,
    ])
  );
};

const click = () => {
  const [person, scope, role, name] = rest;
  const state = readState();
  const lines = browserOrFail(state, person, ["snapshot", "-i", "-s", scope])
    .split("\n")
    .filter((line) => line.includes("[ref=") || line.includes(" ref="));
  const found = lines.filter((line) =>
    line.trim().startsWith(`- ${role} ${JSON.stringify(name)} [`)
  );
  if (found.length !== 1)
    fail(
      `${found.length} "${role}" named "${name}" in ${scope}. It holds:\n${lines
        .filter((line) => line.trim().startsWith(`- ${role} `))
        .join("\n")}`
    );
  browserOrFail(state, person, ["click", `@${/ref=(e\d+)/.exec(found[0])[1]}`]);
  console.log(`clicked ${role} "${name}" in ${scope}`);
};

const paste = async () => {
  const [person, label, text] = rest;
  const state = readState();
  browserOrFail(state, person, ["find", "label", label, "click"]);
  const cdpUrl = browserOrFail(state, person, ["get", "cdp-url"]).trim();
  try {
    await pasteInFocusedField(cdpUrl, state.baseURL, text);
  } catch (failure) {
    fail(`Nothing pasted: ${failure.message}`);
  }
  console.log(`pasted into "${label}"`);
};

const draw = async () => {
  const [person, step, ...labels] = rest;
  const state = readState();
  const ab = (...args) => browserOrFail(state, person, args);
  const canvas = `section#${step} figure[aria-label="Your drawing"] .tl-canvas`;
  ab("wait", canvas);
  ab("eval", "document.activeElement?.blur()");
  ab("scrollintoview", canvas);
  const box = JSON.parse(
    JSON.parse(
      ab(
        "eval",
        `JSON.stringify(document.querySelector(${JSON.stringify(canvas)}).getBoundingClientRect())`
      )
    )
  );
  await drawChainWith(
    {
      canvas: async () => box,
      move: async ({ x, y }, steps) =>
        ab("mouse", "move", String(x), String(y), "--steps", String(steps)),
      down: async () => ab("mouse", "down"),
      up: async () => ab("mouse", "up"),
      press: async (key) => ab("press", key),
      insertText: async (text) => ab("keyboard", "inserttext", text),
    },
    labels
  );
};

const shoot = () => {
  const [person, name] = rest;
  const state = readState();
  const file = join(evidence, name);
  browserOrFail(state, person, ["screenshot", `${file}.png`]);
  const url = browserOrFail(state, person, ["get", "url"]).trim();
  const tree = browserOrFail(state, person, ["snapshot"]);
  const dirty = quiet("git", ["status", "--porcelain"]) ? " and uncommitted changes" : "";
  writeFileSync(
    `${file}.txt`,
    `GitHub id ${person}, ${url}, commit ${state.commit}${dirty}\n\n${tree}`
  );
  console.log(`${relative(root, file)}.png\n${relative(root, file)}.txt`);
};

const stop = async () => {
  const state = readState();
  for (const person of readdirSync(people))
    agentBrowser(state, person, ["close"], "pipe");
  if (isOurs(state)) {
    process.kill(state.pid, "SIGTERM");
    for (let tries = 0; alive(state.pid) && tries < 40; tries++) await wait(250);
    if (alive(state.pid)) fail(`Process ${state.pid} is still running.`);
    const port = new URL(state.baseURL).port;
    if (listeners(port).length > 0) fail(`Port ${port} is still held.`);
  }
  rmSync(scratch, { recursive: true, force: true });
  console.log(`stopped; evidence kept in ${relative(root, evidence)}`);
};

const commands = { start, doctor, as, signin, click, paste, draw, shoot, stop };
if (!commands[command]) fail(USAGE);
await commands[command]();
