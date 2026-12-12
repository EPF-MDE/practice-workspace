import { spawnSync } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { stepScript } from "../shared/step-script";
import { git } from "../shared/test-shell";

const onMain = stepScript(
  "release.yml",
  "check",
  "The tagged commit is on main"
);

const aRepository = () => {
  const dir = mkdtempSync(join(tmpdir(), "release-on-main-"));
  git(dir, "init", "-q", "-b", "main");
  git(dir, "commit", "-q", "--allow-empty", "-m", "older");
  const older = git(dir, "rev-parse", "HEAD");
  git(dir, "commit", "-q", "--allow-empty", "-m", "tip");
  const tip = git(dir, "rev-parse", "HEAD");
  git(dir, "update-ref", "refs/remotes/origin/main", tip);
  git(dir, "checkout", "-q", "-b", "a-branch", older);
  git(dir, "commit", "-q", "--allow-empty", "-m", "never merged");
  const outside = git(dir, "rev-parse", "HEAD");
  return { dir, older, tip, outside };
};

const releaseFrom = (dir: string, commit: string) => {
  git(dir, "checkout", "-q", "--detach", commit);
  return spawnSync("bash", ["-eo", "pipefail", "-c", onMain], {
    cwd: dir,
    encoding: "utf8",
    env: { ...process.env, GITHUB_REF_NAME: "v9.9.9" },
  });
};

describe("a release's tagged commit", () => {
  it("is accepted at the tip of main", () => {
    const { dir, tip } = aRepository();
    expect(releaseFrom(dir, tip).status).toBe(0);
  });

  it("is accepted at an older commit of main", () => {
    const { dir, older } = aRepository();
    expect(releaseFrom(dir, older).status).toBe(0);
  });

  it("is refused outside main, saying how to release it", () => {
    const { dir, outside } = aRepository();
    const result = releaseFrom(dir, outside);
    expect(result.status).toBe(1);
    expect(result.stderr).toContain(
      `The commit of v9.9.9, ${outside}, is not on main. Delete the tag, merge the commit through a pull request, then tag the commit on main.`
    );
  });

  it("is refused when the checkout has no origin/main", () => {
    const { dir, tip } = aRepository();
    git(dir, "update-ref", "-d", "refs/remotes/origin/main");
    const result = releaseFrom(dir, tip);
    expect(result.status).toBe(1);
    expect(result.stderr).toContain("No origin/main");
  });
});
