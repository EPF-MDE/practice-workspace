import { writeFileSync } from "node:fs";
import { required } from "../shared/common";
import { readItems } from "./items";
import { sweep } from "./sweep";

const repo = required("GH_REPO");
const token = required("GITHUB_TOKEN");
const plan = required("STUCK");

const headers = {
  Accept: "application/vnd.github+json",
  Authorization: `Bearer ${token}`,
  "X-GitHub-Api-Version": "2022-11-28",
};

const answer = async (response: Response, what: string): Promise<unknown> => {
  if (!response.ok) throw new Error(`${what} answered ${response.status}`);
  return response.json();
};

const get = async (path: string): Promise<unknown> =>
  answer(
    await fetch(`https://api.github.com/repos/${repo}/${path}`, { headers }),
    `GET ${path}`
  );

const [owner, name] = repo.split("/");

const items = await readItems(async (query, { after }) =>
  answer(
    await fetch("https://api.github.com/graphql", {
      method: "POST",
      headers,
      body: JSON.stringify({ query, variables: { owner, name, after } }),
    }),
    "GraphQL"
  )
);

const outcomes = await sweep(get, items, new Date());
for (const { number, verdict } of outcomes) {
  const said =
    verdict.kind === "leave"
      ? `left: ${verdict.why}`
      : `stuck: ${verdict.died?.url ?? "no run found"}`;
  process.stdout.write(`#${number} ${said}\n`);
}
writeFileSync(
  plan,
  JSON.stringify(
    outcomes
      .filter(({ verdict }) => verdict.kind === "stuck")
      .map(({ number, comment }) => ({ number, comment }))
  )
);
