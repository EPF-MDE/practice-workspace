import { expect, type Locator, test } from "@playwright/test";
import { openStepWith } from "./helpers/material";

const FILE = "https://github.com/me/bakery/blob/main/orders.py";

const source = (lines: string, anchor: string) =>
  `<p><a href="${FILE}${anchor}"><code>orders2.py</code>, ${lines}</a></p>`;
const fence = (...lines: string[]) =>
  `<pre><code class="language-python">${lines.join("\n")}\n</code></pre>`;

const numbers = (section: Locator) =>
  section
    .locator("pre [data-line]")
    .evaluateAll((lines) =>
      lines.map((line) => [
        Number(line.getAttribute("data-line")),
        line.textContent?.trimEnd(),
      ])
    );

test("an excerpt shows its source's line numbers, a blank first line counted, and a copy leaves them out", async ({
  page,
}) => {
  const section = await openStepWith(
    page,
    source("lines 23 to 25", "#L23-L25") + fence("", "import a", "import b")
  );
  await expect(section.locator("pre")).toBeVisible();

  expect(await numbers(section)).toEqual([
    [23, ""],
    [24, "import a"],
    [25, "import b"],
  ]);
  const copied = await section.locator("pre").evaluate((pre) => {
    getSelection()?.selectAllChildren(pre);
    return getSelection()?.toString();
  });
  expect(copied?.trimEnd()).toBe("\nimport a\nimport b");
});

test("excerpts that skip lines are each numbered from the range their source gives", async ({
  page,
}) => {
  const section = await openStepWith(
    page,
    source("lines 60 to 61, then 79 to 80", "#L60-L80") +
      fence("a", "b") +
      fence("c", "d")
  );
  await expect(section.locator("pre")).toHaveCount(2);

  expect(await numbers(section)).toEqual([
    [60, "a"],
    [61, "b"],
    [79, "c"],
    [80, "d"],
  ]);
});

for (const { why, html } of [
  {
    why: "whose length is not its range's",
    html: source("", "#L3-L9") + fence("a", "b"),
  },
  {
    why: "one of whose ranges has another length",
    html:
      source("lines 3 to 4, then 8 to 9", "#L3-L9") + fence("a") + fence("b"),
  },
  {
    why: "whose source names no line",
    html: source("the run", "") + fence("a", "b"),
  },
])
  test(`an excerpt ${why} keeps its source and shows no number`, async ({
    page,
  }) => {
    const section = await openStepWith(page, html);
    await expect(section.locator("pre").first()).toBeVisible();

    await expect(section.getByRole("link", { name: "orders2.py" })).toHaveCount(
      1
    );
    expect(await numbers(section)).toEqual([]);
  });
