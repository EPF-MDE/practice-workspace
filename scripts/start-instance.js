import { execFileSync, spawn } from "node:child_process";
import { resolve } from "node:path";
import { setTimeout as wait } from "node:timers/promises";
import { demoCourse, localInstance } from "../frontend/instance.ts";
import { freePorts } from "./free-ports.ts";

const root = resolve(import.meta.dirname, "..");

export const buildFrontEnd = () =>
  execFileSync("npm", ["--prefix", "frontend", "run", "--silent", "build"], {
    cwd: root,
    stdio: "inherit",
  });

const healthy = async (baseURL) => {
  for (let attempt = 0; attempt < 120; attempt++) {
    try {
      if ((await fetch(`${baseURL}/api/health`)).ok) return;
    } catch {}
    await wait(500);
  }
  throw new Error(`The Demo course did not answer on ${baseURL}`);
};

export const startInstance = async (secret, { port, settings, logs } = {}) => {
  const instance = localInstance(demoCourse, port ?? freePorts(1)[0], secret);
  const [program, ...args] = instance.command;
  const server = spawn(program, args, {
    cwd: instance.cwd,
    stdio: ["ignore", logs ?? "ignore", logs ?? "inherit"],
    env: { ...process.env, ...instance.env, ...settings },
  });
  try {
    await healthy(instance.baseURL);
  } catch (failure) {
    server.kill();
    throw failure;
  }
  return { baseURL: instance.baseURL, server };
};
