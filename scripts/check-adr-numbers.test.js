import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { checkOn } from "./repository-with.js";

const script = join(import.meta.dirname, "check-adr-numbers.js");

const checkFiles = (files) => checkOn("node", script, files);

const adr = "# A decision\n";

describe("check-adr-numbers on the numbers", () => {
  it("passes ADRs numbered from 0001 with no gap, and citations of them", () => {
    const result = checkFiles({
      "docs/adr/0001-one-engine.md": adr,
      "docs/adr/0002-one-process.md":
        "Supersedes [ADR-0001](./0001-one-engine.md).\n",
      "README.md": "See [ADR-0002](./docs/adr/0002-one-process.md).\n",
      ".github/workflows/check.yml": "# Why (ADR-0001)\n",
    });

    expect(result.stderr).toBe("");
    expect(result.status).toBe(0);
  });

  it("refuses two ADRs that share a number", () => {
    const result = checkFiles({
      "docs/adr/0001-one-engine.md": adr,
      "docs/adr/0002-one-process.md": adr,
      "docs/adr/0002-two-apps.md": adr,
    });

    expect(result.stderr).toContain(
      "ADR-0002 is 2 files: docs/adr/0002-one-process.md, docs/adr/0002-two-apps.md"
    );
    expect(result.status).toBe(1);
  });

  it("refuses a gap in the numbers", () => {
    const result = checkFiles({
      "docs/adr/0001-one-engine.md": adr,
      "docs/adr/0003-two-apps.md": adr,
    });

    expect(result.stderr).toContain("ADR-0002 is missing, below ADR-0003");
    expect(result.status).toBe(1);
  });

  it("refuses ADRs that do not start at 0001", () => {
    const result = checkFiles({ "docs/adr/0002-one-process.md": adr });

    expect(result.stderr).toContain("ADR-0001 is missing, below ADR-0002");
    expect(result.status).toBe(1);
  });
});

describe("check-adr-numbers on the citations", () => {
  it("reads no citation in its own files, whose examples cite no real ADR", () => {
    const result = checkFiles({
      "docs/adr/0001-one-engine.md": adr,
      "scripts/check-adr-numbers.js": "// ADR-0099\n",
    });

    expect(result.stderr).toBe("");
    expect(result.status).toBe(0);
  });

  it("refuses a citation of an ADR that does not exist, in any form", () => {
    const result = checkFiles({
      "docs/adr/0001-one-engine.md": "\nSee [the next one](./0002-gone.md).\n",
      "scripts/check-something.js": "console.error('(ADR-0007)');\n",
      "CLAUDE.md": "[it](./docs/adr/0009-gone.md)\n",
    });

    expect(result.stderr).toContain(
      "docs/adr/0001-one-engine.md:2: links to 0002-gone.md, which docs/adr/ does not hold"
    );
    expect(result.stderr).toContain(
      "scripts/check-something.js:1: cites ADR-0007, which no file in docs/adr/ is"
    );
    expect(result.stderr).toContain(
      "CLAUDE.md:1: links to 0009-gone.md, which docs/adr/ does not hold"
    );
    expect(result.status).toBe(1);
  });

  it("refuses a link to an ADR whose number another file now holds", () => {
    const result = checkFiles({
      "docs/adr/0001-one-engine.md": adr,
      "README.md": "[it](./docs/adr/0001-an-older-decision.md)\n",
    });

    expect(result.stderr).toContain(
      "README.md:1: links to 0001-an-older-decision.md, which docs/adr/ does not hold"
    );
    expect(result.status).toBe(1);
  });
});

describe("check-adr-numbers on what reads as a citation", () => {
  it("refuses a bare link to a sibling that docs/adr/ does not hold", () => {
    const result = checkFiles({
      "docs/adr/0001-one-engine.md": "[the next one](0002-gone.md)\n",
    });

    expect(result.stderr).toContain(
      "docs/adr/0001-one-engine.md:1: links to 0002-gone.md, which docs/adr/ does not hold"
    );
    expect(result.status).toBe(1);
  });

  it("reads a link to a sibling as an ADR only inside docs/adr/", () => {
    const result = checkFiles({
      "docs/adr/0001-one-engine.md": adr,
      "docs/notes/README.md": "[the plan](./0002-plan.md)\n",
    });

    expect(result.stderr).toBe("");
    expect(result.status).toBe(0);
  });

  it("reads no citation in a longer number", () => {
    const result = checkFiles({
      "docs/adr/0001-one-engine.md": adr,
      "README.md": "ADR-00020 and ADR-0002a are not ADRs\n",
    });

    expect(result.stderr).toBe("");
    expect(result.status).toBe(0);
  });
});
