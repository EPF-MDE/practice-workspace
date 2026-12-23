import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

export const GROUP = "Willow";
const FIRST_GITHUB_ID = 2001;

const { answers, ...question } = JSON.parse(
  readFileSync(join(import.meta.dirname, "common-question.json"), "utf8")
);

export const students = answers.map(({ name, text }, index) => ({
  githubId: FIRST_GITHUB_ID + index,
  login: name.toLowerCase().replaceAll(" ", "-"),
  name,
  text,
}));

const questionSet = {
  questions: [
    {
      number: 1,
      competency: "C1",
      type: "common",
      follow_up_fallback: question.follow_up,
      ...question,
    },
  ],
};

export const writeTheGroup = () => {
  const folder = mkdtempSync(join(tmpdir(), "rehearse-the-eval-"));
  const roster = join(folder, "roster.csv");
  const lines = students.map(
    ({ login, githubId, name }) =>
      `${login},${githubId},${name},${GROUP},${login}/lendly`
  );
  writeFileSync(
    roster,
    ["github_login,github_id,name,group,evidence_project", ...lines, ""].join(
      "\n"
    )
  );
  const questionSets = join(folder, "question-sets");
  mkdirSync(questionSets);
  for (const { login } of students)
    writeFileSync(
      join(questionSets, `${login}.json`),
      JSON.stringify(questionSet)
    );
  return {
    folder,
    settings: {
      WORKSPACE_ROSTER_FILE: roster,
      WORKSPACE_REPOSITORY_READINGS_DIR: folder,
    },
  };
};
