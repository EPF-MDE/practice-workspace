import { expect, test } from "@playwright/test";
import { openStepWith, SCHEMA } from "./helpers/material";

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
