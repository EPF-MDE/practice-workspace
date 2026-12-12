import { spawnSync } from "node:child_process";
import {
  copyFileSync,
  mkdirSync,
  mkdtempSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { stepScript } from "../shared/step-script";
import { git } from "../shared/test-shell";

const ROOT = join(import.meta.dirname, "../../..");

const theChangeset = stepScript(
  "check.yml",
  "repository",
  "The pull request has a changeset"
);

const aPullRequest = (changeset?: string): string => {
  const dir = mkdtempSync(join(tmpdir(), "changeset-"));
  git(dir, "init", "-q");
  writeFileSync(
    join(dir, "package.json"),
    JSON.stringify({
      name: "practice-workspace",
      private: true,
      version: "0.2.0",
    })
  );
  writeFileSync(join(dir, ".gitignore"), "node_modules\n");
  symlinkSync(join(ROOT, "node_modules"), join(dir, "node_modules"));
  mkdirSync(join(dir, ".changeset"));
  copyFileSync(
    join(ROOT, ".changeset/config.json"),
    join(dir, ".changeset/config.json")
  );
  git(dir, "add", "-A");
  git(dir, "commit", "-q", "-m", "main");
  git(dir, "update-ref", "refs/remotes/origin/main", "HEAD");
  writeFileSync(join(dir, "a-change.txt"), "changed\n");
  if (changeset !== undefined) {
    writeFileSync(join(dir, ".changeset/a-change.md"), changeset);
  }
  git(dir, "add", "-A");
  git(dir, "commit", "-q", "-m", "the pull request");
  return dir;
};

const check = (dir: string, event: string, headRef: string) =>
  spawnSync("bash", ["-e", "-c", theChangeset], {
    cwd: dir,
    encoding: "utf8",
    env: { ...process.env, EVENT: event, HEAD_REF: headRef },
  });

describe("Check's changeset step", () => {
  it("fails a pull request without a changeset", () => {
    const { status } = check(aPullRequest(), "pull_request", "agent/issue-1");

    expect(status).not.toBe(0);
  });

  it("passes a pull request with an empty changeset", () => {
    const { status, stderr } = check(
      aPullRequest("---\n---\n"),
      "pull_request",
      "agent/issue-1"
    );

    expect(stderr).toBe("");
    expect(status).toBe(0);
  });

  it("passes a pull request with a patch changeset", () => {
    const { status } = check(
      aPullRequest('---\n"practice-workspace": patch\n---\n\nA change.\n'),
      "pull_request",
      "agent/issue-1"
    );

    expect(status).toBe(0);
  });

  it("asks nothing of the Version PR, which deletes the changesets", () => {
    const { status } = check(
      aPullRequest(),
      "pull_request",
      "changeset-release/main"
    );

    expect(status).toBe(0);
  });

  it("asks nothing in the merge queue", () => {
    const { status } = check(aPullRequest(), "merge_group", "");

    expect(status).toBe(0);
  });
});
