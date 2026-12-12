import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { stepScript } from "../shared/step-script";
import { git, writeExecutable } from "../shared/test-shell";

const setAgentReview = stepScript(
  "version.yml",
  "version",
  "Set agent-review on the Version PR's generated commit"
);

const HEAD_SHA = "2222222222222222222222222222222222222222";

const aRunThatGeneratedTheVersion = (): { dir: string; generated: string } => {
  const dir = mkdtempSync(join(tmpdir(), "version-"));
  git(dir, "init", "-q");
  writeFileSync(join(dir, "package.json"), '{ "version": "0.2.0" }\n');
  writeFileSync(join(dir, "the-change.md"), "a changeset\n");
  git(dir, "add", "-A");
  git(dir, "commit", "-q", "-m", "main");
  writeFileSync(join(dir, "package.json"), '{ "version": "0.2.1" }\n');
  writeFileSync(join(dir, "CHANGELOG.md"), "## 0.2.1\n");
  git(dir, "rm", "-q", "the-change.md");
  git(dir, "add", "-A");
  const generated = git(dir, "write-tree");
  git(dir, "reset", "-q");
  return { dir, generated };
};

const run = (headTree: (generated: string) => string) => {
  const { dir, generated } = aRunThatGeneratedTheVersion();
  const bin = mkdtempSync(join(tmpdir(), "version-gh-"));
  const posted = join(bin, "posted");
  writeExecutable(
    join(bin, "gh"),
    `#!/bin/bash
case "$*" in
  "api repos/owner/repo/commits/changeset-release/main --jq "*)
    echo "${HEAD_SHA} ${headTree(generated)}" ;;
  "api --method POST repos/owner/repo/statuses/"*) printf '%s\\n' "$@" > "${posted}" ;;
  *) echo "unexpected gh $*" >&2; exit 1 ;;
esac
`
  );
  const result = spawnSync("bash", ["-c", setAgentReview], {
    cwd: dir,
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${bin}:${process.env.PATH}`,
      GH_REPO: "owner/repo",
      RUN_URL: "https://example.com/run",
    },
  });
  const args = existsSync(posted)
    ? readFileSync(posted, "utf8").split("\n")
    : undefined;
  const field = (name: string) =>
    args?.find((arg) => arg.startsWith(`${name}=`))?.slice(name.length + 1);
  return {
    ...result,
    posted: args !== undefined,
    endpoint: args?.find((arg) => arg.startsWith("repos/")),
    state: field("state"),
    context: field("context"),
    link: field("target_url"),
  };
};

describe("version.yml's agent-review status on the Version PR", () => {
  it("sets success on the head when its tree is the one this run generated", () => {
    const { status, stderr, endpoint, state, context, link } = run(
      (generated) => generated
    );

    expect(stderr).toBe("");
    expect(status).toBe(0);
    expect(endpoint).toBe(`repos/owner/repo/statuses/${HEAD_SHA}`);
    expect(state).toBe("success");
    expect(context).toBe("agent-review");
    expect(link).toBe("https://example.com/run");
  });

  it("sets nothing, and fails, when the head's tree is another", () => {
    const { status, stdout, posted } = run(
      () => "3333333333333333333333333333333333333333"
    );

    expect(status).not.toBe(0);
    expect(posted).toBe(false);
    expect(stdout).toContain("no agent-review status set");
  });
});
