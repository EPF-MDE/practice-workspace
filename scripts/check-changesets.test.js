import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { checkOn } from "./repository-with.js";

const script = join(import.meta.dirname, "check-changesets.js");

const checkChangeset = (content) =>
  checkOn("node", script, { ".changeset/a-change.md": content });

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
    const result = checkOn("node", script, {});

    expect(result.stderr).toBe("");
    expect(result.status).toBe(0);
  });
});
