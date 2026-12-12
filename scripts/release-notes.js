import { existsSync, readFileSync } from "node:fs";

const CHANGELOG = "CHANGELOG.md";

const fail = (message) => {
  console.error(`::error::${message}`);
  process.exit(1);
};

const [version] = process.argv.slice(2);
if (!version) fail("Usage: node scripts/release-notes.js <version>");
if (!existsSync(CHANGELOG)) fail(`There is no ${CHANGELOG}.`);

const lines = readFileSync(CHANGELOG, "utf8").split("\n");
const heading = lines.findIndex((line) => line.trimEnd() === `## ${version}`);
if (heading === -1) fail(`${CHANGELOG} has no "## ${version}" section.`);

const next = lines.findIndex(
  (line, index) => index > heading && line.startsWith("## ")
);
const notes = lines
  .slice(heading + 1, next === -1 ? undefined : next)
  .join("\n")
  .trim();
if (!notes) fail(`${CHANGELOG}'s "## ${version}" section is empty.`);

console.log(notes);
