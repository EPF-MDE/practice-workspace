import { chmodSync, copyFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const GITHUB_WRITE = join(import.meta.dirname, "github-write.sh");

export const SLOW_DOWN = [10, 20, 40, 60, 60, 60, 60, 60, 60, 60, 60, 60, 60];

export const addLabel = (repo: string, issue: number | string, label: string) =>
  `api --method POST repos/${repo}/issues/${issue}/labels -f labels[]=${label} --silent`;

export const removeLabel = (
  repo: string,
  issue: number | string,
  label: string
) =>
  `api --method DELETE repos/${repo}/issues/${issue}/labels/${encodeURIComponent(label)} --silent`;

export const commentOn = (repo: string, issue: number | string) =>
  `api --method POST repos/${repo}/issues/${issue}/comments -F body=@`;

export const BODY_FILE = '"${6#body=@}"';

export const putGithubWriteOnPath = (dir: string) => {
  copyFileSync(GITHUB_WRITE, join(dir, "github-write"));
  chmodSync(join(dir, "github-write"), 0o755);
  writeFileSync(
    join(dir, "sleep"),
    `#!/bin/bash\necho "sleep $*" >> "${dir}/sleeps"\n`
  );
  chmodSync(join(dir, "sleep"), 0o755);
};
