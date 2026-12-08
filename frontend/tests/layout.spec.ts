import { expect, test } from "@playwright/test";
import { openStepWith, SCHEMA } from "./helpers/material";
import { togglePathPanel, path, signIn, step } from "./helpers/path";

const LONG_LINE = `[FAIL] ${"a-name-that-never-ends.".repeat(20)}`;
const WIDE = { width: 1280, height: 800 };
const NARROW = { width: 390, height: 800 };

for (const viewport of [WIDE, NARROW])
  test(`an overlong code line leaves the page no wider than a ${viewport.width} px screen`, async ({
    page,
  }) => {
    await page.setViewportSize(viewport);
    const section = await openStepWith(
      page,
      `${SCHEMA}<p>It printed:</p><pre><code>${LONG_LINE}\n</code></pre>`
    );
    await expect(section.getByText(LONG_LINE)).toBeVisible();

    const width = await page.evaluate(
      () => document.documentElement.scrollWidth
    );

    expect(width).toBeLessThanOrEqual(viewport.width);
  });

const paragraphs = (count: number) =>
  Array.from({ length: count }, (_, n) => `<p>Paragraph ${n + 1}.</p>`).join(
    ""
  );
const READING = `<p>Before the Schema.</p>${SCHEMA}<p>The limit is this line:</p><pre><code>limit = 5\n</code></pre>${paragraphs(40)}`;
const QUESTION = {
  type: "field",
  id: "limit",
  kind: "choice",
  label_html: "<p>What is the limit?</p>",
  options: ["Five", "Six"],
};

test("on a wide screen, a Step's Schema stays in view below the top bar while its text scrolls", async ({
  page,
}) => {
  await page.setViewportSize(WIDE);
  const section = await openStepWith(page, READING, [QUESTION]);
  const schema = section.getByRole("img", { name: "The Schema" });
  await expect(schema).toBeVisible();

  const question = section.getByRole("radiogroup", {
    name: "What is the limit?",
  });
  await question.scrollIntoViewIfNeeded();

  await expect(question).toBeInViewport();
  await expect(schema).toBeInViewport({ ratio: 1 });
  const bar = await path(page).boundingBox();
  const shown = await schema.boundingBox();
  const asked = await question.boundingBox();
  if (!bar || !shown || !asked) throw new Error("Not on the screen");
  expect(shown.y).toBeGreaterThanOrEqual(bar.y + bar.height);
  expect(shown.x).toBeGreaterThan(asked.x + asked.width);
});

test("on a wide screen, the text says where its code went and brings it into view", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 400 });
  const section = await openStepWith(page, READING);
  const code = section.getByText("limit = 5");
  await expect(code).not.toBeInViewport();

  await section.getByRole("button", { name: "Code", exact: true }).click();

  await expect(code).toBeInViewport();
});

test("on a narrow screen, a Step is one column in reading order", async ({
  page,
}) => {
  await page.setViewportSize(NARROW);
  const section = await openStepWith(page, READING, [QUESTION]);

  const tops = await Promise.all(
    [
      section.getByText("Before the Schema."),
      section.getByRole("img", { name: "The Schema" }),
      section.getByText("The limit is this line:"),
      section.getByText("limit = 5"),
      section.getByText("Paragraph 1.", { exact: true }),
      section.getByRole("radiogroup", { name: "What is the limit?" }),
    ].map(async (part) => {
      await expect(part).toBeVisible();
      return (await part.boundingBox())?.y ?? Number.NaN;
    })
  );

  expect(tops).toEqual([...tops].sort((a, b) => a - b));
});

test("the top bar opens what a Student keeps beside the Path, and a step's link closes it", async ({
  page,
}) => {
  await signIn(page, 1001);
  await page.goto("/competencies/C2");
  const spent = path(page).getByTestId("time-spent");
  await expect(spent).toBeHidden();

  await togglePathPanel(page);
  await expect(spent).toBeVisible();
  await expect(path(page).getByTestId("evidence-panel")).toBeVisible();
  await path(page).getByTestId("path-closing").getByRole("link").click();

  await expect(spent).toBeHidden();
  await expect(step(page, "closing")).toBeInViewport();
});

const SOURCE =
  '<p><a href="https://github.com/me/bakery/blob/main/orders.py#L3">orders.py, line 3</a></p>';

for (const { what, html, wraps } of [
  {
    what: "a log's overlong line wraps inside its block",
    html: `<pre><code class="language-text">${LONG_LINE}\n</code></pre>`,
    wraps: true,
  },
  {
    what: "an overlong line of source code scrolls inside its block",
    html: `<pre><code class="language-python">${LONG_LINE}\n</code></pre>`,
    wraps: false,
  },
  {
    what: "an overlong numbered line scrolls inside its block",
    html: `${SOURCE}<pre><code class="language-text">${LONG_LINE}\n</code></pre>`,
    wraps: false,
  },
])
  test(what, async ({ page }) => {
    await page.setViewportSize(WIDE);
    const section = await openStepWith(page, html);
    const block = section.locator("pre");
    await expect(block).toContainText(LONG_LINE);

    const fits = await block.evaluate(
      (pre) => pre.scrollWidth <= pre.clientWidth
    );

    expect(fits).toBe(wraps);
  });
