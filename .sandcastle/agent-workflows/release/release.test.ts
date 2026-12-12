import { spawnSync } from "node:child_process";
import {
  copyFileSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { stepScript } from "../shared/step-script";
import { writeExecutable } from "../shared/test-shell";

const RELEASE_NOTES = join(
  import.meta.dirname,
  "../../../scripts/release-notes.js"
);

const theTagIsTheVersion = stepScript(
  "release.yml",
  "check",
  "The tag is package.json's version, with its notes in CHANGELOG.md"
);

const createTheRelease = stepScript(
  "release.yml",
  "release",
  "Create the GitHub Release with the artefact"
);

const CHANGELOG = `# practice-workspace

## 0.2.1

### Patch Changes

- [#244](https://example.com/244) Releases are made with Changesets.

  **For a Course:** nothing to do.

## 0.2.0

### Patch Changes

- [#200](https://example.com/200) An older change.
`;

const aCheckout = (version: string, changelog?: string): string => {
  const dir = mkdtempSync(join(tmpdir(), "release-"));
  writeFileSync(
    join(dir, "package.json"),
    JSON.stringify({
      name: "practice-workspace",
      private: true,
      version,
      type: "module",
    })
  );
  if (changelog !== undefined) {
    writeFileSync(join(dir, "CHANGELOG.md"), changelog);
  }
  mkdirSync(join(dir, "scripts"));
  copyFileSync(RELEASE_NOTES, join(dir, "scripts/release-notes.js"));
  return dir;
};

const run = (script: string, dir: string, tag: string) =>
  spawnSync("bash", ["-e", "-c", script], {
    cwd: dir,
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      GITHUB_REF_NAME: tag,
      ARTEFACT: `practice-workspace-${tag}`,
    },
  });

const check = (tag: string, version: string, changelog?: string) =>
  run(theTagIsTheVersion, aCheckout(version, changelog), tag);

describe("release.yml's first job", () => {
  it("accepts a tag that is v + package.json's version, with its section", () => {
    const { status, stderr } = check("v0.2.1", "0.2.1", CHANGELOG);

    expect(stderr).toBe("");
    expect(status).toBe(0);
  });

  it("refuses a tag that is another version than package.json's", () => {
    const { status, stderr } = check("v0.2.0", "0.2.1", CHANGELOG);

    expect(status).not.toBe(0);
    expect(stderr).toContain("v0.2.1");
  });

  it("refuses a version CHANGELOG.md has no section for", () => {
    const { status, stderr } = check("v0.2.2", "0.2.2", CHANGELOG);

    expect(status).not.toBe(0);
    expect(stderr).toContain("0.2.2");
  });

  it("refuses a version whose section is empty", () => {
    const { status } = check(
      "v0.2.2",
      "0.2.2",
      CHANGELOG.replace("## 0.2.1", "## 0.2.2\n\n## 0.2.1")
    );

    expect(status).not.toBe(0);
  });

  it("refuses a tag when there is no CHANGELOG.md", () => {
    const { status } = check("v0.2.1", "0.2.1");

    expect(status).not.toBe(0);
  });
});

describe("release.yml's release job", () => {
  const release = (tag: string) => {
    const dir = aCheckout(tag.slice(1), CHANGELOG);
    writeExecutable(
      join(dir, "gh"),
      `#!/bin/bash
while [ $# -gt 0 ]; do
  [ "$1" = --notes-file ] && cp "$2" "${dir}/notes"
  shift
done
`
    );
    const result = run(createTheRelease, dir, tag);
    const notes = () => readFileSync(join(dir, "notes"), "utf8");
    return { ...result, notes };
  };

  it("gives the Release the version's section of CHANGELOG.md, and nothing else", () => {
    const { status, notes } = release("v0.2.1");

    expect(status).toBe(0);
    expect(notes()).toBe(
      "### Patch Changes\n\n- [#244](https://example.com/244) Releases are made with Changesets.\n\n  **For a Course:** nothing to do.\n"
    );
  });

  it("creates no Release when the version has no section", () => {
    const { status } = release("v0.3.0");

    expect(status).not.toBe(0);
  });
});
