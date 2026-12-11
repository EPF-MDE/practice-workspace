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

export const WRITING_STUDENTS = [1001, 1042, 1043];
export const RUNS_PER_STUDENT = 100;

const READINGS = "repository-readings";

const idForRun = (githubId: number, run: number) => githubId * 1000 + run;
const loginForRun = (login: string, run: number) => `${login}-run-${run}`;

export function studentForThisRun(githubId: number, testInfo: TestInfo) {
  if (!WRITING_STUDENTS.includes(githubId))
    throw new Error(`${githubId} is not in WRITING_STUDENTS`);
  const run =
    testInfo.repeatEachIndex * (testInfo.project.retries + 1) + testInfo.retry;
  if (run >= RUNS_PER_STUDENT)
    throw new Error(
      `Run ${run} has no Student: the test roster holds ${RUNS_PER_STUDENT} runs per writing Student`
    );
  return idForRun(githubId, run);
}

export function writeRosterWithAStudentPerRun(
  roster: string,
  readings: string,
  into: string
) {
  const [header = "", ...rows] = readFileSync(roster, "utf8")
    .trim()
    .split("\n");
  const columns = header.split(",");
  const login = columns.indexOf("github_login");
  const id = columns.indexOf("github_id");
  const copies: string[] = [];
  mkdirSync(join(into, READINGS), { recursive: true });
  for (const file of readdirSync(join(readings, READINGS)))
    copyFileSync(join(readings, READINGS, file), join(into, READINGS, file));

  for (const row of rows) {
    const cells = row.split(",");
    const githubId = Number(cells[id]);
    if (!WRITING_STUDENTS.includes(githubId)) continue;
    const fixture = join(readings, READINGS, `${cells[login]}.json`);
    const reading = existsSync(fixture)
      ? JSON.parse(readFileSync(fixture, "utf8"))
      : undefined;
    for (let run = 0; run < RUNS_PER_STUDENT; run++) {
      const copy = [...cells];
      copy[login] = loginForRun(cells[login] ?? "", run);
      copy[id] = String(idForRun(githubId, run));
      copies.push(copy.join(","));
      if (reading)
        writeFileSync(
          join(into, READINGS, `${copy[login]}.json`),
          JSON.stringify({
            ...reading,
            student: { ...reading.student, login: copy[login] },
          })
        );
    }
  }
  const written = join(into, "roster.csv");
  writeFileSync(written, [header, ...rows, ...copies].join("\n") + "\n");
  return { roster: written, readings: into };
}
