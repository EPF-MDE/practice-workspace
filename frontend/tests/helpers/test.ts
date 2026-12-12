import { test as base } from "@playwright/test";

export { expect } from "@playwright/test";

export const test = base.extend({
  page: async ({ page }, runTest) => {
    await runTest(page);
    await page.unrouteAll({ behavior: "ignoreErrors" });
  },
});
