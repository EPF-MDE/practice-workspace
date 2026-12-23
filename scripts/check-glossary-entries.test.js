import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { checkOn } from "./repository-with.js";

const script = join(import.meta.dirname, "check-glossary-entries.js");

const checkGlossary = (contents) =>
  checkOn("node", script, { "GLOSSARY.md": contents });

const words = (count) => Array(count).fill("word").join(" ");

describe("check-glossary-entries", () => {
  it("passes an entry at the limit, its Avoid list left out", () => {
    const result = checkGlossary(
      `# Glossary\n\n**Loan**: ${words(79)} _Avoid_: lease, reservation\n`
    );

    expect(result.stderr).toBe("");
    expect(result.status).toBe(0);
  });

  it("refuses an entry over the limit, naming it and its length", () => {
    const result = checkGlossary(
      `**Batch**: short\n\n**Loan**: ${words(80)} _Avoid_: lease\n`
    );

    expect(result.stderr).toContain("GLOSSARY.md:3: Loan, 81 words");
    expect(result.stderr).not.toContain("Batch");
    expect(result.status).toBe(1);
  });

  it("counts an entry's later paragraphs, up to the next entry or heading", () => {
    const result = checkGlossary(
      `**Loan**: ${words(40)}\n\n${words(40)}\n\n**Batch**: short\n\n## Next\n\n${words(90)}\n`
    );

    expect(result.stderr).toContain("GLOSSARY.md:1: Loan, 81 words");
    expect(result.stderr).not.toContain("Batch");
    expect(result.status).toBe(1);
  });
});
