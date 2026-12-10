import { mkdirSync, mkdtempSync, utimesSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { describe, expect, it } from "vitest";
import { staleBuild } from "./stale-build.ts";

const BUILT = new Date("2026-12-10T10:00:00Z");
const BEFORE = new Date("2026-12-10T09:00:00Z");
const AFTER = new Date("2026-12-10T11:00:00Z");

function repository(files: Record<string, Date>) {
  const root = mkdtempSync(join(tmpdir(), "stale-build-"));
  for (const [path, modified] of Object.entries(files)) {
    const file = join(root, path);
    mkdirSync(dirname(file), { recursive: true });
    writeFileSync(file, "");
    utimesSync(file, modified, modified);
  }
  return join(root, "frontend");
}

const sources = {
  "frontend/src/main.tsx": BEFORE,
  "frontend/src/packages/practice/Path.tsx": BEFORE,
  "frontend/index.html": BEFORE,
  "frontend/vite.config.ts": BEFORE,
  "frontend/tsconfig.build.json": BEFORE,
  "frontend/package-lock.json": BEFORE,
};

describe("staleBuild on the build", () => {
  it("passes a build newer than every input", () => {
    const frontend = repository({
      ...sources,
      "frontend/dist/index.html": BUILT,
    });

    expect(staleBuild(frontend)).toBeUndefined();
  });

  it("names a source file changed after the build, and what to run", () => {
    const frontend = repository({
      ...sources,
      "frontend/src/packages/practice/Path.tsx": AFTER,
      "frontend/dist/index.html": BUILT,
    });

    const stale = staleBuild(frontend);
    expect(stale).toContain("frontend/src/packages/practice/Path.tsx");
    expect(stale).toContain("npm run build");
  });

  it("asks for a build when there is none", () => {
    const frontend = repository(sources);

    const stale = staleBuild(frontend);
    expect(stale).toContain("frontend/dist/index.html");
    expect(stale).toContain("npm run build");
  });

  it("passes when the back end serves its own static build instead", () => {
    const frontend = repository({
      ...sources,
      "frontend/src/main.tsx": AFTER,
      "backend/static/index.html": BEFORE,
    });

    expect(staleBuild(frontend)).toBeUndefined();
  });
});

describe("staleBuild on the inputs of the build", () => {
  it.each([
    "frontend/index.html",
    "frontend/vite.config.ts",
    "frontend/tsconfig.build.json",
    "frontend/package-lock.json",
    "frontend/public/favicon.svg",
    "frontend/.env",
    "frontend/.env.production.local",
  ])("counts %s as an input of the build", (input) => {
    const frontend = repository({
      ...sources,
      [input]: AFTER,
      "frontend/dist/index.html": BUILT,
    });

    expect(staleBuild(frontend)).toContain(input);
  });

  it("ignores a file that is no input of the build", () => {
    const frontend = repository({
      ...sources,
      "frontend/tests/home.spec.ts": AFTER,
      "frontend/playwright.config.ts": AFTER,
      "frontend/.envrc": AFTER,
      "frontend/dist/index.html": BUILT,
    });

    expect(staleBuild(frontend)).toBeUndefined();
  });
});
