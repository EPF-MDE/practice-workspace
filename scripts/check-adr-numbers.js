import { readFileSync, statSync } from "node:fs";

const ADR_FILE = /^docs\/adr\/(\d{4})-[^/]+\.md$/;
const NUMBER_CITATION = /ADR-(\d{4})/g;
const FILE_CITATIONS = [
  /adr\/(\d{4}-[^/)\s#]*\.md)/g,
  /\]\(\.\/(\d{4}-[^/)\s#]*\.md)/g,
];

const ALLOWED = new Set([
  "scripts/check-adr-numbers.js",
  "scripts/check-adr-numbers.test.js",
]);

const adrName = (number) => `ADR-${String(number).padStart(4, "0")}`;

const files = process.argv.slice(2);

const adrsByNumber = new Map();
const adrNames = new Set();
for (const file of files) {
  const match = ADR_FILE.exec(file);
  if (!match) continue;
  const number = Number(match[1]);
  adrsByNumber.set(number, [...(adrsByNumber.get(number) ?? []), file]);
  adrNames.add(file.slice("docs/adr/".length));
}

const shared = [...adrsByNumber.entries()]
  .filter(([, adrs]) => adrs.length > 1)
  .map(
    ([number, adrs]) =>
      `${adrName(number)} is ${adrs.length} files: ${adrs.join(", ")}`
  );

const highest = Math.max(0, ...adrsByNumber.keys());
const missing = Array.from({ length: highest }, (_, index) => index + 1)
  .filter((number) => !adrsByNumber.has(number))
  .map((number) => `${adrName(number)} is missing, below ${adrName(highest)}`);

const citationsIn = (file) => {
  if (ALLOWED.has(file) || !statSync(file).isFile()) return [];
  const text = readFileSync(file, "utf8");
  if (text.includes("\0")) return [];
  return text.split("\n").flatMap((line, index) => {
    const where = `${file}:${index + 1}`;
    const numbers = [...line.matchAll(NUMBER_CITATION)]
      .filter((match) => !adrsByNumber.has(Number(match[1])))
      .map(
        (match) =>
          `${where}: cites ${adrName(Number(match[1]))}, which no file in docs/adr/ is`
      );
    const names = FILE_CITATIONS.flatMap((pattern) => [
      ...line.matchAll(pattern),
    ])
      .filter((match) => !adrNames.has(match[1]))
      .map(
        (match) =>
          `${where}: links to ${match[1]}, which docs/adr/ does not hold`
      );
    return [...numbers, ...names];
  });
};

const found = [...shared, ...missing, ...files.flatMap(citationsIn)];

if (found.length > 0) {
  console.error("The ADRs' numbers do not hold:\n");
  for (const line of found) {
    console.error(`  ${line}`);
  }
  console.error(`
Each ADR in docs/adr/ has a number of its own, and they run from 0001 with no
gap. A new ADR takes the number after the highest on the base branch; if
another pull request took it first, take the next one. A citation names an ADR
that exists.`);
  process.exit(1);
}
