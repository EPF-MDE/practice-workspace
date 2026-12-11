import { spawnSync } from "node:child_process";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const rule = join(import.meta.dirname, "door.jq");

const doorOf = ({
  body,
  files = [{ filename: "README.md" }],
  changedFiles,
}) => {
  const result = spawnSync("jq", ["-c", "-f", rule], {
    input: JSON.stringify({
      body,
      files,
      changedFiles: changedFiles ?? files.length,
    }),
    encoding: "utf8",
  });
  expect(result.stderr).toBe("");
  return JSON.parse(result.stdout);
};

const withDoor = (door) =>
  `## Summary\n\nA change.\n\n## Merge Danger\n\n**Door:** ${door}\r\n\n**Blast Radius:** small\n`;

describe("door, on the body's Door line", () => {
  it("opens a pull request whose one Door line reads two-way and whose diff touches no guarded path", () => {
    expect(doorOf({ body: withDoor("two-way") }).door).toBe("two-way");
  });

  it("keeps a one-way pull request for a person", () => {
    expect(doorOf({ body: withDoor("one-way") })).toEqual({
      door: "one-way",
      reason: "the body's Door line reads `one-way`, not `two-way`",
    });
  });

  it("keeps a pull request with no Door line for a person", () => {
    expect(doorOf({ body: "## Summary\n\nDoor: two-way\n" }).door).toBe(
      "one-way"
    );
    expect(doorOf({ body: null }).door).toBe("one-way");
  });

  it("keeps a Door line that reads anything else for a person", () => {
    for (const door of ["two-way, mostly", "<one-way or two-way>", "Two-Way"]) {
      expect(doorOf({ body: withDoor(door) }).door).toBe("one-way");
    }
  });

  it("keeps a body with two Door lines for a person", () => {
    const body = `${withDoor("two-way")}\n**Door:** one-way\n`;
    expect(doorOf({ body }).door).toBe("one-way");
  });
});

describe("door, on the paths the diff touches", () => {
  it("overrides a two-way claim on a pull request that touches a workflow", () => {
    expect(
      doorOf({
        body: withDoor("two-way"),
        files: [
          { filename: "README.md" },
          { filename: ".github/workflows/agent-review.yml" },
        ],
      })
    ).toEqual({
      door: "one-way",
      reason:
        "it claims two-way but touches `.github/workflows/agent-review.yml`, which only a person merges",
    });
  });

  it("overrides a two-way claim on a pull request that touches the factory's brakes, this rule or the script every workflow writes to GitHub with", () => {
    for (const filename of [
      ".husky/pre-commit",
      "scripts/pre-commit.sh",
      "scripts/check-steps.sh",
      "scripts/check-workflow-triggers.js",
      "scripts/door.jq",
      ".sandcastle/agent-workflows/shared/github-write.sh",
    ]) {
      expect(
        doorOf({ body: withDoor("two-way"), files: [{ filename }] }).door
      ).toBe("one-way");
    }
  });

  it("overrides a two-way claim on a pull request that renames a workflow away", () => {
    const files = [
      {
        filename: "docs/old-review.yml",
        previous_filename: ".github/workflows/agent-review.yml",
      },
    ];
    expect(doorOf({ body: withDoor("two-way"), files }).door).toBe("one-way");
  });
});

describe("door, on what it cannot or need not check", () => {
  it("does not mistake a path that only starts like a guarded one", () => {
    const files = [
      { filename: "docs/.github/notes.md" },
      { filename: "scripts/pre-commit.sh.md" },
    ];
    expect(doorOf({ body: withDoor("two-way"), files }).door).toBe("two-way");
  });

  it("keeps a pull request for a person when GitHub did not list every file", () => {
    expect(doorOf({ body: withDoor("two-way"), changedFiles: 3001 }).door).toBe(
      "one-way"
    );
  });
});
