import { expect, test } from "@playwright/test";
import { FILE, openStepWith } from "./helpers/material";

const HIGHLIGHTED =
  '<pre><code class="language-python">\n' +
  '<span class="k">def</span><span class="w"> </span><span class="nf">total</span><span class="p">():</span>\n' +
  '    <span class="k">return</span> <span class="mi">2</span>  <span class="c1"># two</span>\n' +
  "</code></pre>";

const RED = "rgb(207, 34, 46)";
const PURPLE = "rgb(130, 80, 223)";
const BLUE = "rgb(5, 80, 174)";
const GREY = "rgb(110, 119, 129)";

test("a highlighted excerpt shows its tokens in colour, numbered, and copies as plain code", async ({
  page,
}) => {
  const section = await openStepWith(
    page,
    `<p><a href="${FILE}#L4-L6"><code>orders.py</code></a></p>${HIGHLIGHTED}`
  );
  const pre = section.locator("pre");
  await expect(pre).toBeVisible();

  for (const [token, colour] of [
    [".k", RED],
    [".nf", PURPLE],
    [".mi", BLUE],
    [".c1", GREY],
  ] as const)
    await expect(pre.locator(token).first()).toHaveCSS("color", colour);
  expect(
    await pre
      .locator("[data-line]")
      .evaluateAll((lines) =>
        lines.map((line) => [
          line.getAttribute("data-line"),
          line.textContent?.trimEnd(),
        ])
      )
  ).toEqual([
    ["4", ""],
    ["5", "def total():"],
    ["6", "    return 2  # two"],
  ]);
  const copied = await pre.evaluate((element) => {
    getSelection()?.selectAllChildren(element);
    return getSelection()?.toString();
  });
  expect(copied?.trimEnd()).toBe("\ndef total():\n    return 2  # two");
});

test("a fence in no known language stays plain text", async ({ page }) => {
  const section = await openStepWith(
    page,
    "<pre><code>a &lt; b\n</code></pre>"
  );

  await expect(section.locator("pre")).toHaveText("a < b");
  await expect(section.locator("pre span")).toHaveCount(0);
});

test("a YAML value shows as a string, beside its green key", async ({
  page,
}) => {
  const section = await openStepWith(
    page,
    '<pre><code class="language-yaml"><span class="nt">runs-on</span><span class="p">:</span> <span class="l l-Scalar l-Scalar-Plain">ubuntu-latest</span>\n</code></pre>'
  );

  await expect(section.locator(".nt")).toHaveCSS("color", "rgb(17, 99, 41)");
  await expect(section.locator(".l-Scalar-Plain")).toHaveCSS(
    "color",
    "rgb(10, 48, 105)"
  );
});
