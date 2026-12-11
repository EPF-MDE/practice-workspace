import { required } from "../shared/common";
import { countSlots } from "./count";
import { capOf } from "./slots";
import { type Read, waitForASlot } from "./wait-for-a-slot";

const repo = required("GH_REPO");
const token = required("GITHUB_TOKEN");
const run = Number(required("GITHUB_RUN_ID"));
const runner = required("RUNNER_NAME");

const cap = capOf(process.env.AGENT_SLOTS);
if (cap.warning !== null) process.stdout.write(`${cap.warning}\n`);

class Failed extends Error {}

const get = async (path: string): Promise<unknown> => {
  const response = await fetch(`https://api.github.com/repos/${repo}/${path}`, {
    headers: {
      Accept: "application/vnd.github+json",
      Authorization: `Bearer ${token}`,
      "X-GitHub-Api-Version": "2022-11-28",
    },
  });
  if (!response.ok) {
    throw new Failed(`GET ${path} answered ${response.status}`);
  }
  return response.json();
};

const read: Read = async () => {
  try {
    return await countSlots(get, run);
  } catch (error) {
    return { failed: error instanceof Error ? error.message : String(error) };
  }
};

const outcome = await waitForASlot({
  read,
  me: { run, runner },
  cap: cap.slots,
  clock: {
    now: () => Date.now(),
    sleep: (ms) => new Promise((resolve) => setTimeout(resolve, ms)),
  },
  log: (line) => process.stdout.write(`${line}\n`),
});

process.exit(outcome === "start" ? 0 : 1);
