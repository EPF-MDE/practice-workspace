import { matchesGlob } from "node:path";
import { describe, expect, it } from "vitest";
import { pushPaths } from "../shared/step-script";

const startsARun = (changed: string): boolean =>
  pushPaths("agent-update-open-prs.yml").some((pattern) =>
    matchesGlob(changed, pattern)
  );

describe("a push to main that brings the open pull requests onto it", () => {
  it.each([
    "GLOSSARY.md",
    "EVAL_GLOSSARY.md",
    "FACTORY_GLOSSARY.md",
    "READING_GLOSSARY.md",
    "GLOSSARY-MAP.md",
    "NEW_GLOSSARY.md",
    "CODING_STANDARDS.md",
    ".sandcastle/agent-workflows/review/prompt.md",
    ".claude/skills/code-review/SKILL.md",
  ])("is one that changes only %s", (changed) => {
    expect(startsARun(changed)).toBe(true);
  });

  it.each(["README.md", "docs/GLOSSARY.md", "backend/app/main.py"])(
    "is not one that changes only %s",
    (changed) => {
      expect(startsARun(changed)).toBe(false);
    }
  );
});
