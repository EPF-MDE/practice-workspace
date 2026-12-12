import { spawnSync } from "node:child_process";
import {
  chmodSync,
  existsSync,
  mkdtempSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, it } from "vitest";
import { describeWhereBashRunsTheStep } from "../shared/bash-version";
import { stepScript } from "../shared/step-script";

const replay = (step: string, fakes: Record<string, string>) => {
  const dir = mkdtempSync(join(tmpdir(), "review-delta-step-"));
  writeFileSync(join(dir, "calls"), "");
  for (const [command, body] of Object.entries(fakes)) {
    writeFileSync(
      join(dir, command),
      `#!/bin/bash\necho "${command} $*" >> "${dir}/calls"\n${body}\n`
    );
    chmodSync(join(dir, command), 0o755);
  }
  const script = stepScript("agent-review.yml", "review", step).replaceAll(
    "/tmp/",
    `${dir}/`
  );
  const result = spawnSync("bash", ["-e", "-c", script], {
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      GH_REPO: "owner/repo",
      PR_NUMBER: "7",
    },
  });
  const file = (name: string) =>
    existsSync(join(dir, name))
      ? readFileSync(join(dir, name), "utf8")
      : undefined;
  return {
    status: result.status,
    stdout: result.stdout,
    file,
    calls: file("calls") ?? "",
  };
};

const HISTORY =
  '{"data":{"repository":{"pullRequest":{"timelineItems":{"nodes":[]}}}}}';

describeWhereBashRunsTheStep("finding the last reviewed head", () => {
  it("keeps the pull request's history, read in one query", () => {
    const { status, file, calls } = replay("Find the last reviewed head", {
      gh: `echo '${HISTORY}'`,
    });

    expect(status).toBe(0);
    expect(file("review-timeline.json")?.trim()).toBe(HISTORY);
    expect(calls.match(/^gh /gm)).toHaveLength(1);
    expect(calls).toContain("owner=owner");
    expect(calls).toContain("name=repo");
    expect(calls).toContain("number=7");
  });

  it("keeps no history, and does not fail, when GitHub does not answer", () => {
    const { status, file, stdout } = replay("Find the last reviewed head", {
      gh: 'echo "{\\"partial\\":" ; echo "HTTP 502" >&2; exit 1',
    });

    expect(status).toBe(0);
    expect(file("review-timeline.json")).toBeUndefined();
    expect(stdout).toMatch(/^::warning::/m);
  });
});

describeWhereBashRunsTheStep("choosing the delta or the full review", () => {
  it("leaves no choice, so the full review runs, when the choice breaks", () => {
    const { status, file, stdout } = replay(
      "Choose the delta or the full review",
      {
        npx: `echo '{"kind":"delta"}' > "$(dirname "$0")/review-choice.json"; exit 1`,
      }
    );

    expect(status).toBe(0);
    expect(file("review-choice.json")).toBeUndefined();
    expect(stdout).toMatch(/^::warning::/m);
  });
});
