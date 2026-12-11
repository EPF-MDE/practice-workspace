import { spawnSync } from "node:child_process";
import { chmodSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { commentOn, putGithubWriteOnPath } from "./fake-github-write";

type GitHub = {
  branch?: boolean;
  storeFails?: number;
  storeAnswer?: string;
};

const SCREENSHOT = "fake png bytes";

const fakeGitHub = (dir: string, storeAnswer: string) => {
  writeFileSync(
    join(dir, "gh"),
    `#!/bin/bash
echo "$*" >> "${dir}/calls"
case "$*" in
  "api repos/R/git/ref/heads/agent-evidence --silent")
    [ -e "${dir}/branch" ] || { echo "gh: Not Found (HTTP 404)" >&2; exit 1; } ;;
  *"repos/R/git/trees"*) echo '{"sha":"the-tree"}' ;;
  *"repos/R/git/commits"*) echo '{"sha":"the-commit"}' ;;
  *"repos/R/git/refs"*) touch "${dir}/branch" ;;
  "api --method PUT repos/R/contents/"*)
    left=$(cat "${dir}/store-failures")
    if [ "$left" -gt 0 ]; then
      echo $((left - 1)) > "${dir}/store-failures"
      echo "gh: ${storeAnswer}" >&2; exit 1
    fi
    jq -r .content "$6" | base64 -d > "${dir}/stored" ;;
  "api --method POST repos/R/issues/7/comments"*) cp "\${6#body=@}" "${dir}/posted" ;;
  *) echo "unexpected gh $*" >&2; exit 1 ;;
esac
`
  );
  chmodSync(join(dir, "gh"), 0o755);
};

const commentWithScreenshot = (
  body: string,
  { branch = true, storeFails = 0, storeAnswer = "HTTP 504" }: GitHub
) => {
  const dir = mkdtempSync(join(tmpdir(), "github-write-screenshots-"));
  putGithubWriteOnPath(dir);
  const png = join(dir, "after.png");
  writeFileSync(png, SCREENSHOT);
  writeFileSync(join(dir, "verdict.md"), body.replaceAll("PNG", png));
  writeFileSync(join(dir, "calls"), "");
  writeFileSync(join(dir, "store-failures"), String(storeFails));
  if (branch) writeFileSync(join(dir, "branch"), "");
  fakeGitHub(dir, storeAnswer);
  const result = spawnSync(
    join(dir, "github-write"),
    ["comment", "7", "--body-file", join(dir, "verdict.md"), "--attach", png],
    {
      encoding: "utf8",
      env: { ...process.env, PATH: `${dir}:${process.env.PATH}`, GH_REPO: "R" },
    }
  );
  const read = (file: string) => {
    try {
      return readFileSync(join(dir, file), "utf8");
    } catch {
      return undefined;
    }
  };
  return {
    status: result.status,
    calls: (read("calls") ?? "").split("\n").filter(Boolean),
    stored: read("stored"),
    posted: read("posted"),
  };
};

const hashOf = (text: string) =>
  spawnSync("git", ["hash-object", "--stdin"], {
    input: text,
    encoding: "utf8",
  }).stdout.trim();

const URL = `https://github.com/R/raw/agent-evidence/evidence/${hashOf(SCREENSHOT)}.png`;

describe("github-write, on a comment's screenshots", () => {
  it("stores them on the evidence branch and links them from a REST comment", () => {
    const { status, calls, stored, posted } = commentWithScreenshot(
      "## Standards: PASS\n\n![after](PNG)",
      {}
    );

    expect(status).toBe(0);
    expect(stored).toBe(SCREENSHOT);
    expect(posted).toBe(`## Standards: PASS\n\n![after](${URL})`);
    expect(calls.at(-1)?.startsWith(commentOn("R", 7))).toBe(true);
    expect(calls.some((call) => call.startsWith("issue comment"))).toBe(false);
  });

  it("shows a screenshot the body does not name at its end", () => {
    const { posted } = commentWithScreenshot("## Spec: PASS", {});

    expect(posted).toBe(`## Spec: PASS\n\n![after.png](${URL})`);
  });

  it("makes the evidence branch the first time a comment needs it", () => {
    const { status, calls, stored } = commentWithScreenshot("PNG", {
      branch: false,
    });

    expect(status).toBe(0);
    expect(calls).toContain(
      "api --method POST repos/R/git/refs -f ref=refs/heads/agent-evidence -f sha=the-commit --silent"
    );
    expect(stored).toBe(SCREENSHOT);
  });

  it("tries the upload again while GitHub fails", () => {
    const { status, posted } = commentWithScreenshot("PNG", { storeFails: 2 });

    expect(status).toBe(0);
    expect(posted).toBe(URL);
  });

  it("counts a screenshot already stored as stored", () => {
    const { status, posted } = commentWithScreenshot("PNG", {
      storeFails: 1,
      storeAnswer: "sha wasn't supplied (HTTP 422)",
    });

    expect(status).toBe(0);
    expect(posted).toBe(URL);
  });

  it("posts no comment when a screenshot could not be stored", () => {
    const { status, posted } = commentWithScreenshot("PNG", {
      storeFails: 1,
      storeAnswer: "Resource not accessible by integration (HTTP 403)",
    });

    expect(status).not.toBe(0);
    expect(posted).toBeUndefined();
  });
});
