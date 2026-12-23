import { readFileSync } from "node:fs";

const MAX_WORDS = 80;
const ENTRY = /^\*\*(.+?)\*\*:/;
const HEADING = /^#{1,6}\s/;
const AVOID_LIST = /\s_Avoid_:.*$/;

const wordsIn = (text) => text.split(/\s+/).filter(Boolean).length;

const entriesOf = (file) => {
  const entries = [];
  let entry = null;
  readFileSync(file, "utf8")
    .split(/\r?\n/)
    .forEach((line, index) => {
      const name = line.match(ENTRY)?.[1];
      if (name) {
        entry = { file, line: index + 1, name, words: 0 };
        entries.push(entry);
      } else if (HEADING.test(line)) {
        entry = null;
      }
      if (entry) entry.words += wordsIn(line.replace(AVOID_LIST, ""));
    });
  return entries;
};

const tooLong = process.argv
  .slice(2)
  .flatMap(entriesOf)
  .filter(({ words }) => words > MAX_WORDS);

if (tooLong.length > 0) {
  console.error(
    `These glossary entries are over ${MAX_WORDS} words, their Avoid list left out:\n`
  );
  for (const { file, line, name, words } of tooLong) {
    console.error(`  ${file}:${line}: ${name}, ${words} words`);
  }
  console.error(`
An entry says what the word means, and what it is not. Leave how it behaves to
the code and its tests, and why to an ADR in docs/adr/.`);
  process.exit(1);
}
