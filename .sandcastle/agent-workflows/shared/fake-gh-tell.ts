import { spawnSync } from "node:child_process";
import {
  mkdirSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { putGithubWriteOnPath } from "./fake-github-write";
import { stepScript } from "./step-script";
import { writeExecutable } from "./test-shell";

export const AT = "@";
export const ZERO_WIDTH_JOINER = "‍";
export const ACTIONS_TOKEN = "the-jobs-github-token";

export type Author = { login: string; type: "User" | "Bot" };

export const aPerson: Author = { login: "pr-author", type: "User" };
export const aBot: Author = { login: "renovate[bot]", type: "Bot" };

export type Told = { pr: string; token: string; body: string };

type Tell = {
  workflow: string;
  filesUnderTmp?: Record<string, string>;
  env?: Record<string, string>;
  author?: Author;
  state?: string;
};

const TELL_STEP = "Tell the person the pull request waits for";

const fakeGh = (dir: string, author: Author, state: string) => {
  mkdirSync(join(dir, "told"));
  writeExecutable(
    join(dir, "gh"),
    `#!/bin/bash
case "$*" in
  "api repos/owner/repo/pulls/"*" --jq "*) echo "${state} ${author.type} ${author.login}" ;;
  "api --method POST repos/owner/repo/issues/"*"/comments -F body=@"*)
    told="${dir}/told/$(ls "${dir}/told" | wc -l | tr -d ' ')"
    mkdir "$told"
    printf '%s' "$GH_TOKEN" > "$told/token"
    printf '%s' "$4" > "$told/endpoint"
    cat "\${6#body=@}" > "$told/body" ;;
  *) echo "unexpected gh $*" >&2; exit 1 ;;
esac
`
  );
  putGithubWriteOnPath(dir);
};

const readTold = (dir: string): Told[] =>
  readdirSync(join(dir, "told"))
    .sort((a, b) => Number(a) - Number(b))
    .map((each) => {
      const file = (name: string) =>
        readFileSync(join(dir, "told", each, name), "utf8");
      return {
        pr: file("endpoint").split("/")[4] ?? "",
        token: file("token"),
        body: file("body"),
      };
    });

export const tellThePerson = ({
  workflow,
  filesUnderTmp = {},
  env = {},
  author = aPerson,
  state = "open",
}: Tell) => {
  const dir = mkdtempSync(join(tmpdir(), "tell-"));
  mkdirSync(join(dir, "tmp"));
  for (const [name, content] of Object.entries(filesUnderTmp)) {
    mkdirSync(dirname(join(dir, "tmp", name)), { recursive: true });
    writeFileSync(join(dir, "tmp", name), content);
  }
  fakeGh(dir, author, state);
  const script = stepScript(workflow, "tell", TELL_STEP).replaceAll(
    "/tmp/",
    `${dir}/tmp/`
  );
  const result = spawnSync("bash", ["-c", script], {
    encoding: "utf8",
    env: {
      ...process.env,
      PATH: `${dir}:${process.env.PATH}`,
      RUNNER_TEMP: dir,
      GH_REPO: "owner/repo",
      GH_TOKEN: ACTIONS_TOKEN,
      ...env,
    },
  });
  return { status: result.status, stderr: result.stderr, told: readTold(dir) };
};

export const stopsOf = (dir: string): Record<string, string> => {
  const stops = join(dir, "tmp", "stops");
  let names: string[] = [];
  try {
    names = readdirSync(stops);
  } catch {
    return {};
  }
  return Object.fromEntries(
    names.map((name) => [name, readFileSync(join(stops, name), "utf8")])
  );
};

export const asArtifacts = (
  stopsByPullRequest: Record<string, Record<string, string>>
): Record<string, string> =>
  Object.fromEntries(
    Object.entries(stopsByPullRequest).flatMap(([pr, stops]) =>
      Object.entries(stops).map(([name, content]) => [
        `stops/stops-${pr}/${name}`,
        content,
      ])
    )
  );

export const mentionsIn = (body: string): string[] =>
  [
    ...body.matchAll(new RegExp(`${AT}(?!${ZERO_WIDTH_JOINER})([\\w-]+)`, "g")),
  ].map((match) => match[1] ?? "");
