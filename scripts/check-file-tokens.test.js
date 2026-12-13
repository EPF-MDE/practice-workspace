import { spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const script = join(import.meta.dirname, "check-file-tokens.js");

const checkIn = (files, paths) => {
  const root = mkdtempSync(join(tmpdir(), "check-file-tokens-"));
  for (const [file, contents] of Object.entries(files)) {
    writeFileSync(join(root, file), contents);
  }
  mkdirSync(join(root, "skills"));
  symlinkSync("skills", join(root, "linked-skills"));
  return spawnSync("node", [script, ...paths], {
    cwd: root,
    encoding: "utf8",
  });
};

describe("check-file-tokens", () => {
  it("passes a symlink to a directory, as git lists .agents/skills", () => {
    const result = checkIn({ "small.md": "A line.\n" }, [
      "small.md",
      "linked-skills",
    ]);

    expect(result.stderr).toBe("");
    expect(result.status).toBe(0);
  });

  it("still refuses a file over 5000 tokens beside such a symlink", () => {
    const result = checkIn({ "big.md": "x".repeat(20_004) }, [
      "linked-skills",
      "big.md",
    ]);

    expect(result.stderr).toContain("big.md: ~5001 tokens, over 5000");
    expect(result.status).toBe(1);
  });

  it("passes GLOSSARY.md at the root between 5000 and 10000 tokens", () => {
    const result = checkIn({ "GLOSSARY.md": "x".repeat(40_000) }, [
      "GLOSSARY.md",
    ]);

    expect(result.stderr).toBe("");
    expect(result.status).toBe(0);
  });

  it("refuses GLOSSARY.md at the root over 10000 tokens", () => {
    const result = checkIn({ "GLOSSARY.md": "x".repeat(40_004) }, [
      "GLOSSARY.md",
    ]);

    expect(result.stderr).toContain("GLOSSARY.md: ~10001 tokens, over 10000");
    expect(result.status).toBe(1);
  });

  it("still refuses any other file over 5000 tokens", () => {
    const result = checkIn({ "OTHER.md": "x".repeat(20_004) }, ["OTHER.md"]);

    expect(result.stderr).toContain("OTHER.md: ~5001 tokens, over 5000");
    expect(result.status).toBe(1);
  });
});
