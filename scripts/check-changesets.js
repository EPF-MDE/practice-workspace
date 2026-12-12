import { readFileSync } from "node:fs";
import { parseChangesetFile } from "changesets-action-parse";

const refusalOf = (file) => {
  try {
    parseChangesetFile(readFileSync(file, "utf8"));
    return [];
  } catch (error) {
    return [`${file}: ${error.message}`];
  }
};

const refused = process.argv.slice(2).flatMap(refusalOf);

if (refused.length > 0) {
  console.error("The Version workflow cannot parse these changesets:\n");
  for (const refusal of refused) {
    console.error(`${refusal}\n`);
  }
  console.error(`Between the two "---", write only the package and its bump, such as
"practice-workspace": patch, or nothing for an empty changeset. No "_:" metadata:
name the pull request in the text instead, such as "A change (#244)."

ADR-0021 says why this check reads them with the action's parser, and when to
remove it.`);
  process.exit(1);
}
