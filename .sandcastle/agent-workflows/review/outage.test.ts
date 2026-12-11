import { spawnSync } from "node:child_process";
import {
  chmodSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, it } from "vitest";
import { describeWhereBashRunsTheStep } from "../shared/bash-version";
import { putGithubWriteOnPath } from "../shared/fake-github-write";
import { stepScript } from "../shared/step-script";

const CLEANUP = [
  "Post the verdict on the pull request",
  "Mark blocked on failure or a rejected push",
  "Always remove in-progress",
];

const NINE_MINUTES = 9 * 60;

const fakeGitHubDownUntil = (dir: string, upAt: number) => {
  writeFileSync(join(dir, "now"), "0");
  writeFileSync(join(dir, "labels"), "agent:in-progress\n");
  writeFileSync(join(dir, "comments"), "");
  writeFileSync(join(dir, "writes"), "");
  writeFileSync(
    join(dir, "gh"),
    `#!/bin/bash
now=$(cat "${dir}/now")
if [ "$now" -lt ${upAt} ]; then
  echo "HTTP 504: 504 Gateway Timeout (https://api.github.com/graphql)" >&2
  exit 1
fi
case "$*" in
  "api --method POST repos/R/issues/7/labels -f labels[]="*)
    echo "\${6#labels[]=}" >> "${dir}/labels"
    echo "add \${6#labels[]=}" >> "${dir}/writes" ;;
  "api --method DELETE repos/R/issues/7/labels/"*)
    gone=$(printf '%s' "\${4##*/}" | sed 's/%3A/:/g')
    grep -vx "$gone" "${dir}/labels" > "${dir}/labels.next" || true
    mv "${dir}/labels.next" "${dir}/labels"
    echo "remove $gone" >> "${dir}/writes" ;;
  "api repos/R/git/ref/heads/agent-evidence --silent") ;;
  *"repos/R/git/"*) echo '{"sha":"made"}' ;;
  "api --method PUT repos/R/contents/evidence/"*)
    echo "store screenshot" >> "${dir}/writes" ;;
  "api --method POST repos/R/issues/7/comments -F body=@"*)
    cat "\${6#body=@}" >> "${dir}/comments"
    echo "comment" >> "${dir}/writes" ;;
  *) echo "unexpected gh $*" >&2; exit 1 ;;
esac
`
  );
  chmodSync(join(dir, "gh"), 0o755);
  putGithubWriteOnPath(dir);
  writeFileSync(
    join(dir, "sleep"),
    `#!/bin/bash\necho $(( $(cat "${dir}/now") + $1 )) > "${dir}/now"\n`
  );
};

const replay187 = (upAt: number) => {
  const dir = mkdtempSync(join(tmpdir(), "outage-"));
  mkdirSync(join(dir, "tmp", "evidence"), { recursive: true });
  writeFileSync(
    join(dir, "tmp", "review-verdict.md"),
    "## Standards: PASS\n\n## Spec: CHANGES REQUESTED\n"
  );
  writeFileSync(join(dir, "tmp", "evidence", "after.png"), "");
  fakeGitHubDownUntil(dir, upAt);
  const statuses = CLEANUP.map((name) => {
    const script = stepScript("agent-review.yml", "review", name).replaceAll(
      "/tmp/",
      `${dir}/tmp/`
    );
    return spawnSync("bash", ["-c", script], {
      encoding: "utf8",
      env: {
        ...process.env,
        PATH: `${dir}:${process.env.PATH}`,
        GH_REPO: "R",
        PR_NUMBER: "7",
        RUN_URL: "https://run",
        SLOT: "success",
        JOB: "failure",
        FALLBACK: "",
        FALLBACK_URL: "",
      },
    }).status;
  });
  const lines = (file: string) =>
    readFileSync(join(dir, file), "utf8").split("\n").filter(Boolean);
  return {
    statuses,
    labels: lines("labels"),
    writes: lines("writes"),
    comments: readFileSync(join(dir, "comments"), "utf8"),
  };
};

describeWhereBashRunsTheStep(
  "#187's review run, when GitHub fails every write for nine minutes",
  () => {
    it("still ends with the verdict, agent:blocked on, and agent:in-progress off", () => {
      const { statuses, labels, writes, comments } = replay187(NINE_MINUTES);

      expect(statuses).toEqual([0, 0, 0]);
      expect(labels).toEqual(["agent:blocked"]);
      expect(writes).toEqual([
        "store screenshot",
        "comment",
        "add agent:blocked",
        "remove agent:in-progress",
      ]);
      expect(comments).toContain("## Standards: PASS");
      expect(comments).toMatch(/\/raw\/agent-evidence\/evidence\/\w+\.png/);
    });

    it("fails each cleanup step, red, when GitHub never comes back", () => {
      const { statuses, labels, writes } = replay187(Number.MAX_SAFE_INTEGER);

      expect(statuses.every((status) => status !== 0)).toBe(true);
      expect(labels).toEqual(["agent:in-progress"]);
      expect(writes).toEqual([]);
    });
  }
);
