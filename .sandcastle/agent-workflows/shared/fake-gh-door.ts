import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import {
  addLabel,
  BODY_FILE,
  commentOn,
  removeLabel,
} from "./fake-github-write";

export type ChangedFile = { filename: string; previous_filename?: string };

export type DoorAnswers = {
  body: string;
  files: ChangedFile[];
  rule?: "missing";
  autoMerge?: "refused";
};

const DOOR_RULE = join(import.meta.dirname, "../../../scripts/door.jq");

export const withDoor = (door: string): string =>
  `## Summary\n\nA change.\n\n## Merge Danger\n\n**Door:** ${door}\n\n**Blast Radius:** small\n`;

export const twoWay: DoorAnswers = {
  body: withDoor("two-way"),
  files: [{ filename: "README.md" }],
};

export const answersTheDoor = (
  dir: string,
  pr: number,
  { body, files, rule, autoMerge }: DoorAnswers
): string => {
  writeFileSync(join(dir, "answer-door.jq"), readFileSync(DOOR_RULE));
  writeFileSync(
    join(dir, "answer-pr.json"),
    JSON.stringify({ body, changedFiles: files.length })
  );
  writeFileSync(join(dir, "answer-files.json"), JSON.stringify(files));
  return `  "api repos/owner/repo/contents/scripts/door.jq?ref=main -H Accept: application/vnd.github.raw") ${rule === "missing" ? `echo '{"message":"Not Found"}'; exit 1` : `cat "${dir}/answer-door.jq"`} ;;
  "pr view ${pr} --json body,changedFiles") cat "${dir}/answer-pr.json" ;;
  "api --paginate repos/owner/repo/pulls/${pr}/files?per_page=100") cat "${dir}/answer-files.json" ;;
  "pr merge ${pr} --auto --match-head-commit "*) ${autoMerge === "refused" ? `echo "auto-merge refused" >> "${dir}/calls"; exit 1` : `echo "auto-merge $6" >> "${dir}/calls"`} ;;
  "pr merge ${pr} --disable-auto") echo "auto-merge off" >> "${dir}/calls" ;;
  "${removeLabel("owner/repo", pr, "merge:by-hand")}") ;;
  "label create merge:by-hand "*) ;;
  "${addLabel("owner/repo", pr, "merge:by-hand")}") echo "merge:by-hand" >> "${dir}/calls" ;;
  "${commentOn("owner/repo", pr)}"*)
    if grep -q "auto-merge off" ${BODY_FILE}; then echo "door comment"; else echo "comment"; fi >> "${dir}/calls" ;;`;
};
