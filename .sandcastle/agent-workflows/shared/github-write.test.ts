import { spawnSync } from "node:child_process";
import { chmodSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import {
  addLabel,
  commentOn,
  putGithubWriteOnPath,
  removeLabel,
  DELAYS,
} from "./fake-github-write";

type GitHub = {
  fails?: number;
  answer?: string;
};

const GATEWAY_TIMEOUT = "gh: 504 Gateway Timeout (HTTP 504)";

const githubWrite = (args: string[], { fails = 0, answer = "" }: GitHub) => {
  const dir = mkdtempSync(join(tmpdir(), "github-write-"));
  putGithubWriteOnPath(dir);
  writeFileSync(join(dir, "calls"), "");
  writeFileSync(join(dir, "sleeps"), "");
  writeFileSync(join(dir, "failures"), String(fails));
  writeFileSync(
    join(dir, "gh"),
    `#!/bin/bash
echo "$*" >> "${dir}/calls"
for arg in "$@"; do
  case "$arg" in body=@*) cp "\${arg#body=@}" "${dir}/body" ;; esac
done
left=$(cat "${dir}/failures")
if [ "$left" -gt 0 ]; then
  echo $((left - 1)) > "${dir}/failures"
  ${answer ? `echo "${answer}" >&2; exit 1` : `echo "${GATEWAY_TIMEOUT}" >&2; exit 1`}
fi
`
  );
  chmodSync(join(dir, "gh"), 0o755);
  const result = spawnSync(join(dir, "github-write"), args, {
    encoding: "utf8",
    env: { ...process.env, PATH: `${dir}:${process.env.PATH}`, GH_REPO: "R" },
  });
  const lines = (file: string) =>
    readFileSync(join(dir, file), "utf8").split("\n").filter(Boolean);
  const read = (file: string) => {
    try {
      return readFileSync(join(dir, file), "utf8");
    } catch {
      return undefined;
    }
  };
  return {
    status: result.status,
    stdout: result.stdout,
    calls: lines("calls"),
    sleeps: lines("sleeps").map((line) => Number(line.split(" ")[1])),
    body: read("body"),
  };
};

const ADD = ["label", "7", "--add", "agent:blocked"];

describe("github-write, when GitHub fails for a while", () => {
  it("writes once when GitHub answers", () => {
    const { status, calls, sleeps } = githubWrite(ADD, {});

    expect(status).toBe(0);
    expect(calls).toEqual([addLabel("R", 7, "agent:blocked")]);
    expect(sleeps).toEqual([]);
  });

  it("tries again after each 504, waiting longer each time", () => {
    const { status, calls, sleeps } = githubWrite(ADD, { fails: 4 });

    expect(status).toBe(0);
    expect(calls).toHaveLength(5);
    expect(sleeps).toEqual([10, 20, 40, 60]);
  });

  it("outlasts a nine-minute outage, trying for more than ten minutes", () => {
    const { status, sleeps } = githubWrite(ADD, {
      fails: DELAYS.length,
    });

    expect(status).toBe(0);
    expect(sleeps).toEqual(DELAYS);
    expect(sleeps.reduce((sum, each) => sum + each, 0)).toBeGreaterThan(600);
  });

  it("fails after its last try when GitHub never answers", () => {
    const { status, stdout, calls } = githubWrite(ADD, { fails: 1000 });

    expect(status).not.toBe(0);
    expect(calls).toHaveLength(DELAYS.length + 1);
    expect(stdout).toContain("::error::");
  });

  it.each([
    ["a rate limit", "gh: API rate limit exceeded (HTTP 429)"],
    ["a 502", "HTTP 502: 502 Bad Gateway (https://api.github.com/graphql)"],
    ["a network error", "Post https://api.github.com: connection reset"],
  ])("tries again after %s", (_, answer) => {
    const { status, calls } = githubWrite(ADD, { fails: 1, answer });

    expect(status).toBe(0);
    expect(calls).toHaveLength(2);
  });
});

describe("github-write, when GitHub refuses", () => {
  it.each([
    ["422", "gh: Validation Failed (HTTP 422)"],
    ["404", "gh: Not Found (HTTP 404)"],
    ["403", "gh: Resource not accessible by integration (HTTP 403)"],
  ])("fails at once on a %s", (_, answer) => {
    const { status, calls, sleeps } = githubWrite(ADD, { fails: 1, answer });

    expect(status).not.toBe(0);
    expect(calls).toHaveLength(1);
    expect(sleeps).toEqual([]);
  });

  it("counts removing a label that is already gone as done", () => {
    const { status, calls } = githubWrite(
      ["label", "7", "--remove", "agent:in-progress"],
      { fails: 1, answer: "gh: Label does not exist (HTTP 404)" }
    );

    expect(status).toBe(0);
    expect(calls).toEqual([removeLabel("R", 7, "agent:in-progress")]);
  });

  it("stops at the first label it could not write", () => {
    const { status, calls } = githubWrite(
      ["label", "7", "--add", "agent:blocked", "--remove", "agent:in-progress"],
      { fails: 1, answer: "gh: Validation Failed (HTTP 422)" }
    );

    expect(status).not.toBe(0);
    expect(calls).toEqual([addLabel("R", 7, "agent:blocked")]);
  });
});

describe("github-write, on labels and reviews", () => {
  it("moves labels in the order given", () => {
    const { status, calls } = githubWrite(
      ["label", "7", "--remove", "agent:review", "--add", "agent:in-progress"],
      {}
    );

    expect(status).toBe(0);
    expect(calls).toEqual([
      removeLabel("R", 7, "agent:review"),
      addLabel("R", 7, "agent:in-progress"),
    ]);
  });

  it("posts a review from its JSON file", () => {
    const { status, calls } = githubWrite(
      ["review", "7", "/tmp/review.json"],
      {}
    );

    expect(status).toBe(0);
    expect(calls).toEqual([
      "api --method POST repos/R/pulls/7/reviews --input /tmp/review.json --silent",
    ]);
  });

  it("opens an issue with no label, and prints only its address", () => {
    const dir = mkdtempSync(join(tmpdir(), "issue-"));
    const file = join(dir, "issue.md");
    writeFileSync(file, "The finding.");

    const { status, calls, body, stdout } = githubWrite(
      ["issue", "Merge the two modules", file],
      { fails: 1 }
    );

    expect(status).toBe(0);
    expect(calls.at(-1)).toBe(
      `api --method POST repos/R/issues -f title=Merge the two modules -F body=@${file} --jq .html_url`
    );
    expect(body).toBe("The finding.");
    expect(stdout).toBe("");
  });

  it("refuses a call it does not know, writing nothing", () => {
    const { status, calls } = githubWrite(["label", "7", "--toggle", "x"], {});

    expect(status).toBe(2);
    expect(calls).toEqual([]);
  });
});

describe("github-write, on comments", () => {
  it("posts a comment's text through the REST API", () => {
    const { status, calls, body } = githubWrite(
      ["comment", "7", "--body", "Rebased: `main` moved."],
      {}
    );

    expect(status).toBe(0);
    expect(calls).toHaveLength(1);
    expect(calls[0]?.startsWith(commentOn("R", 7))).toBe(true);
    expect(body).toBe("Rebased: `main` moved.");
  });
});
