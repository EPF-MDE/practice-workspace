import { readFileSync } from "node:fs";

const RAW_WRITE =
  /\bgh\s+(pr\s+(edit|comment|review)|issue\s+(edit|comment))\b/;

const rawWritesIn = (file) =>
  readFileSync(file, "utf8")
    .split("\n")
    .flatMap((line, index) =>
      !line.trimStart().startsWith("#") && RAW_WRITE.test(line)
        ? [`${file}:${index + 1}: ${line.trim()}`]
        : []
    );

const found = process.argv.slice(2).flatMap(rawWritesIn);

if (found.length > 0) {
  console.error("These lines write to GitHub without github-write:\n");
  for (const line of found) {
    console.error(`  ${line}`);
  }
  console.error(`
Call github-write instead, which retries a write through GitHub's REST API for
eleven minutes and fails the step if GitHub never takes it (ADR-0020):
  github-write label <number> --add <label> --remove <label>
  github-write comment <number> --body-file <file> [--attach <file>]
  github-write review <pull request number> <review JSON file>`);
  process.exit(1);
}
