import {
  copyFileSync,
  existsSync,
  mkdirSync,
  readdirSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
import { join } from "node:path";
import type { TestInfo } from "@playwright/test";

const WRITING_STUDENTS = [
  1001, 1011, 1012, 1021, 1022, 1031, 1032, 1033, 1042, 1043, 1051, 1052, 1061,
  1062, 1071, 1081, 5001,
];
export const RUNS_PER_STUDENT = 100;

const READINGS = "repository-readings";

export const idForRun = (githubId: number, run: number) =>
  githubId * 1000 + run;
export const loginForRun = (login: string, run: number) =>
  `${login}-run-${run}`;

export const runOf = (testInfo: TestInfo) =>
  testInfo.repeatEachIndex * (testInfo.project.retries + 1) + testInfo.retry;

export function studentForThisRun(githubId: number, testInfo: TestInfo) {
  if (!WRITING_STUDENTS.includes(githubId))
    throw new Error(`${githubId} is not in WRITING_STUDENTS`);
  const run = runOf(testInfo);
  if (run >= RUNS_PER_STUDENT)
    throw new Error(
      `Run ${run} has no Student: the test roster holds ${RUNS_PER_STUDENT} runs per writing Student`
    );
  return idForRun(githubId, run);
}

export function writeRosterWithAStudentPerRun(
  roster: string,
  fixtures: string,
  into: string
) {
  const [header = "", ...rows] = readFileSync(roster, "utf8")
    .trim()
    .split("\n");
  const columns = header.split(",");
  const loginColumn = columns.indexOf("github_login");
  const idColumn = columns.indexOf("github_id");
  const copies: string[] = [];
  mkdirSync(join(into, READINGS), { recursive: true });
  for (const file of readdirSync(join(fixtures, READINGS)))
    copyFileSync(join(fixtures, READINGS, file), join(into, READINGS, file));

  for (const row of rows) {
    const cells = row.split(",");
    const githubId = Number(cells[idColumn]);
    if (!WRITING_STUDENTS.includes(githubId)) continue;
    const fixture = join(fixtures, READINGS, `${cells[loginColumn]}.json`);
    const reading = existsSync(fixture)
      ? JSON.parse(readFileSync(fixture, "utf8"))
      : undefined;
    for (let run = 0; run < RUNS_PER_STUDENT; run++) {
      const copy = [...cells];
      copy[loginColumn] = loginForRun(cells[loginColumn] ?? "", run);
      copy[idColumn] = String(idForRun(githubId, run));
      copies.push(copy.join(","));
      if (reading)
        writeFileSync(
          join(into, READINGS, `${copy[loginColumn]}.json`),
          JSON.stringify({
            ...reading,
            student: { ...reading.student, login: copy[loginColumn] },
          })
        );
    }
  }
  const written = join(into, "roster.csv");
  writeFileSync(written, [header, ...rows, ...copies].join("\n") + "\n");
  return { roster: written, readings: into };
}
