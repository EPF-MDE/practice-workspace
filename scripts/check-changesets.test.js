import { spawnSync } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const script = join(import.meta.dirname, "check-changesets.js");

const checkChangeset = (content) => {
  const file = join(
    mkdtempSync(join(tmpdir(), "check-changesets-")),
    "a-change.md"
  );
  writeFileSync(file, content);
  return spawnSync("node", [script, file], { encoding: "utf8" });
};

describe("check-changesets", () => {
  it("refuses the `_:` metadata the Version workflow takes for a package", () => {
    const result = checkChangeset(`---
"practice-workspace": patch
_:
  pr: 244
---

A change.
`);

    expect(result.stderr).toContain("a-change.md: could not parse changeset");
    expect(result.stderr).toContain('invalid release type for package "_"');
    expect(result.stderr).toContain(
      "name the pull request in the text instead"
    );
    expect(result.status).toBe(1);
  });

  it("passes a patch changeset that names its pull request in the text", () => {
    const result = checkChangeset(`---
"practice-workspace": patch
---

A change (#244).
`);

    expect(result.stderr).toBe("");
    expect(result.status).toBe(0);
  });

  it("passes an empty changeset", () => {
    const result = checkChangeset("---\n---\n");

    expect(result.stderr).toBe("");
    expect(result.status).toBe(0);
  });

  it("passes when no changeset is left, as on the Version PR", () => {
    const result = spawnSync("node", [script], { encoding: "utf8" });

    expect(result.stderr).toBe("");
    expect(result.status).toBe(0);
  });
});
