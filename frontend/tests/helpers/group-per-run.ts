import {
  cpSync,
  existsSync,
  mkdirSync,
  readdirSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
import { join } from "node:path";
import type { TestInfo } from "@playwright/test";
import {
  idForRun,
  loginForRun,
  RUNS_PER_STUDENT,
  runOf,
} from "./student-per-run";

export const A_STUDENT_PER_GROUP = {
  Willow: { block: "willow", githubId: 1001 },
  Cedar: { block: "cedar", githubId: 1002 },
};
export type GroupName = keyof typeof A_STUDENT_PER_GROUP;

const RUNS_PER_GROUP = 20;
const GROUPS_PER_RUN = 2;
const FIXTURES = ["repository-readings", "question-sets", "evidence-records"];
const COURSE_SETTINGS = ["course.toml", "eval.toml"];

const groupForRun = (group: string, run: number) => `${group} run ${run}`;
const blockForRun = (block: string, run: number) => `${block}-run-${run}`;
const idOfTheGroupsStudent = (githubId: number, run: number) =>
  idForRun(githubId, RUNS_PER_STUDENT + run);
const loginOfTheGroupsStudent = (login: string, run: number) =>
  loginForRun(login, RUNS_PER_STUDENT + run);

export function groupForThisRun(
  group: GroupName,
  testInfo: TestInfo,
  { another = false } = {}
) {
  if (runOf(testInfo) >= RUNS_PER_GROUP)
    throw new Error(
      `Run ${runOf(testInfo)} has no Group: the test Course holds ${RUNS_PER_GROUP} runs per Group`
    );
  const run = runOf(testInfo) + (another ? RUNS_PER_GROUP : 0);
  return {
    name: groupForRun(group, run),
    studentId: idOfTheGroupsStudent(A_STUDENT_PER_GROUP[group].githubId, run),
  };
}

const runs = () =>
  Array.from({ length: RUNS_PER_GROUP * GROUPS_PER_RUN }, (_, run) => run);

function tablesOfEachGroup(settings: string) {
  const tables = new Map<string, string>();
  for (const table of settings.split(/^(?=\[)/m)) {
    const name = /^name = "(.*)"$/m.exec(table)?.[1];
    if (table.startsWith("[[groups]]") && name) tables.set(name, table);
    else if (table.startsWith("[groups.") && tables.size) {
      const last = [...tables.keys()].at(-1) ?? "";
      tables.set(last, (tables.get(last) ?? "") + table);
    }
  }
  return tables;
}

function withAGroupPerRun(settings: string) {
  const copies: string[] = [];
  for (const [group, tables] of tablesOfEachGroup(settings)) {
    const block = A_STUDENT_PER_GROUP[group as GroupName]?.block;
    if (!block) continue;
    for (const run of runs())
      copies.push(
        tables
          .replace(`name = "${group}"`, `name = "${groupForRun(group, run)}"`)
          .replace(`block = "${block}"`, `block = "${blockForRun(block, run)}"`)
      );
  }
  return [settings.trimEnd(), ...copies].join("\n\n") + "\n";
}

function blockEnd(lines: string[], start: number) {
  let depth = 0;
  for (let at = start; at < lines.length; at++) {
    if (/^::: ?\S/.test(lines[at] ?? "")) depth++;
    else if (/^:::\s*$/.test(lines[at] ?? "")) depth--;
    if (depth === 0) return at;
  }
  throw new Error(`The block at line ${start + 1} never closes`);
}

function contentWithAGroupPerRun(content: string) {
  const lines = content.split("\n");
  const out: string[] = [];
  for (let at = 0; at < lines.length; at++) {
    const opened = Object.values(A_STUDENT_PER_GROUP).find(
      ({ block }) => lines[at] === `::: ${block}`
    );
    if (!opened) {
      out.push(lines[at] ?? "");
      continue;
    }
    const end = blockEnd(lines, at);
    const body = lines.slice(at + 1, end + 1);
    out.push(lines[at] ?? "", ...body);
    for (const run of runs())
      out.push("", `::: ${blockForRun(opened.block, run)}`, ...body);
    at = end;
  }
  return out.join("\n");
}

function writeCourse(courseFolder: string, into: string) {
  const course = join(into, "course");
  cpSync(courseFolder, course, { recursive: true });
  for (const file of COURSE_SETTINGS) {
    const path = join(course, file);
    if (existsSync(path))
      writeFileSync(path, withAGroupPerRun(readFileSync(path, "utf8")));
  }
  for (const file of readdirSync(course).filter((f) => f.endsWith(".md"))) {
    const path = join(course, file);
    writeFileSync(path, contentWithAGroupPerRun(readFileSync(path, "utf8")));
  }
  return course;
}

function copyFixtures(fixtures: string, into: string) {
  const readings = join(into, "readings");
  for (const kind of FIXTURES) {
    mkdirSync(join(readings, kind), { recursive: true });
    if (existsSync(join(fixtures, kind)))
      cpSync(join(fixtures, kind), join(readings, kind), { recursive: true });
  }
  return readings;
}

function copyEachFixture(readings: string, login: string, copy: string) {
  for (const kind of FIXTURES) {
    const fixture = join(readings, kind, `${login}.json`);
    if (!existsSync(fixture)) continue;
    const read = JSON.parse(readFileSync(fixture, "utf8"));
    const renamed = {
      ...read,
      ...(read.login && { login: copy }),
      ...(read.student && { student: { ...read.student, login: copy } }),
    };
    writeFileSync(
      join(readings, kind, `${copy}.json`),
      JSON.stringify(renamed)
    );
  }
}

type InstanceFiles = { courseFolder: string; roster: string; fixtures: string };

export function writeCourseWithAGroupPerRun(
  { courseFolder, roster, fixtures }: InstanceFiles,
  into: string
) {
  const lines = readFileSync(roster, "utf8").trim().split("\n");
  const columns = (lines[0] ?? "").split(",");
  const column = (name: string) => columns.indexOf(name);
  const readings = copyFixtures(fixtures, into);
  const copies: string[] = [];
  for (const [group, { githubId }] of Object.entries(A_STUDENT_PER_GROUP)) {
    const cells = lines
      .map((line) => line.split(","))
      .find((row) => row[column("github_id")] === String(githubId));
    if (!cells) throw new Error(`${githubId} is not in ${roster}`);
    const login = cells[column("github_login")] ?? "";
    for (const run of runs()) {
      const copy = [...cells];
      copy[column("github_login")] = loginOfTheGroupsStudent(login, run);
      copy[column("github_id")] = String(idOfTheGroupsStudent(githubId, run));
      copy[column("group")] = groupForRun(group, run);
      copies.push(copy.join(","));
      copyEachFixture(readings, login, loginOfTheGroupsStudent(login, run));
    }
  }
  const written = join(into, "roster.csv");
  writeFileSync(written, [...lines, ...copies].join("\n") + "\n");
  return {
    course: writeCourse(courseFolder, into),
    roster: written,
    readings,
  };
}
