import { spawnSync } from "node:child_process";
import * as fs from "node:fs";
import { required } from "../shared/common";
import { CHOICE_FILE, chooseReview, type Git } from "./delta";

const TIMELINE = "/tmp/review-timeline.json";

const git: Git = (...args) => {
  const { status, stdout } = spawnSync("git", args, {
    encoding: "utf8",
    maxBuffer: 64 * 1024 * 1024,
  });
  return { status: status ?? 128, stdout };
};

const check = (): boolean => {
  if (process.env.DOCS_ONLY === "true") {
    console.error("Docs only: the check workflow runs npm run check.");
    return true;
  }
  return spawnSync("npm", ["run", "check"], { stdio: "inherit" }).status === 0;
};

const choice = chooseReview({
  timeline: fs.existsSync(TIMELINE)
    ? JSON.parse(fs.readFileSync(TIMELINE, "utf8"))
    : undefined,
  head: required("HEAD_SHA"),
  base: `origin/${required("BASE_REF")}`,
  git,
  check,
});
fs.writeFileSync(CHOICE_FILE, JSON.stringify(choice, null, 2));
console.error(
  choice.kind === "delta"
    ? `Delta review against ${choice.reviewed}: ${choice.command} (${choice.lines} changed lines).`
    : `Full review: ${choice.why}.`
);
