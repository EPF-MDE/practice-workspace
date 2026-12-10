import { existsSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";

const INPUT_FOLDERS = ["src", "public"];
const INPUT_FILE =
  /^(index\.html|vite\.config\.\w+|tsconfig.*\.json|package(-lock)?\.json|\.env(\..+)?)$/;
const BUILD = "dist/index.html";
const BACKEND_STATIC = "../backend/static/index.html";
const REBUILD = "run `npm run build` in frontend/ before the browser tests";

type Input = { path: string; modified: number };

const filesIn = (folder: string): string[] =>
  existsSync(folder)
    ? readdirSync(folder, { recursive: true, encoding: "utf8" })
        .map((name) => join(folder, name))
        .filter((path) => statSync(path).isFile())
    : [];

const newest = (inputs: Input[]) =>
  inputs.reduce<Input | undefined>(
    (found, input) =>
      found === undefined || input.modified > found.modified ? input : found,
    undefined
  );

export function staleBuild(frontend: string): string | undefined {
  if (existsSync(join(frontend, BACKEND_STATIC))) return undefined;
  const built = join(frontend, BUILD);
  if (!existsSync(built)) return `frontend/${BUILD} is missing: ${REBUILD}.`;

  const inputs = [
    ...readdirSync(frontend)
      .filter((name) => INPUT_FILE.test(name))
      .map((name) => join(frontend, name)),
    ...INPUT_FOLDERS.flatMap((folder) => filesIn(join(frontend, folder))),
  ].map((path) => ({ path, modified: statSync(path).mtimeMs }));
  const latest = newest(inputs);
  if (latest === undefined || latest.modified <= statSync(built).mtimeMs)
    return undefined;
  return `frontend/dist is older than frontend/${relative(frontend, latest.path)}: ${REBUILD}.`;
}
