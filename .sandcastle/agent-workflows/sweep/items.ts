import { z } from "zod";
import { IN_PROGRESS, type Item } from "./stuck";

const LABEL_EVENTS_READ = 100;

const fields = `
  nodes {
    number
    state
    labels(first: 100) { nodes { name } }
    timelineItems(itemTypes: [LABELED_EVENT], last: ${LABEL_EVENTS_READ}) {
      nodes { ... on LabeledEvent { createdAt label { name } } }
    }
  }
  pageInfo { hasNextPage endCursor }`;

const CONNECTIONS: [Item["kind"], string][] = [
  ["issue", "issues"],
  ["pull request", "pullRequests"],
];

const queryOf = (connection: string): string => `
query($owner: String!, $name: String!, $after: String) {
  repository(owner: $owner, name: $name) {
    items: ${connection}(states: OPEN, labels: ["${IN_PROGRESS}"], first: 50, after: $after) {${fields}
    }
  }
}`;

const Node = z.object({
  number: z.number(),
  state: z.string(),
  labels: z.object({ nodes: z.array(z.object({ name: z.string() })) }),
  timelineItems: z.object({
    nodes: z.array(
      z.object({
        createdAt: z.string().optional(),
        label: z.object({ name: z.string() }).optional(),
      })
    ),
  }),
});

const Connection = z.object({
  nodes: z.array(Node),
  pageInfo: z.object({
    hasNextPage: z.boolean(),
    endCursor: z.string().nullable(),
  }),
});

const ItemsPage = z.object({
  data: z.object({ repository: z.object({ items: Connection }) }),
});

export type Query = (
  query: string,
  variables: { after: string | null }
) => Promise<unknown>;

const itemOf =
  (kind: Item["kind"]) =>
  (node: z.infer<typeof Node>): Item => ({
    number: node.number,
    kind,
    open: node.state === "OPEN",
    labels: node.labels.nodes.map(({ name }) => name),
    labelledAt:
      node.timelineItems.nodes
        .filter(({ label }) => label?.name === IN_PROGRESS)
        .map(({ createdAt }) => createdAt ?? null)
        .at(-1) ?? null,
  });

export const readItems = async (query: Query): Promise<Item[]> => {
  const items: Item[] = [];
  for (const [kind, connection] of CONNECTIONS) {
    let after: string | null = null;
    for (;;) {
      const answer: unknown = await query(queryOf(connection), { after });
      const { nodes, pageInfo } = ItemsPage.parse(answer).data.repository.items;
      items.push(...nodes.map(itemOf(kind)));
      if (!pageInfo.hasNextPage) break;
      after = pageInfo.endCursor;
    }
  }
  return items;
};
