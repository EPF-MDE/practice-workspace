import { test as base } from "@playwright/test";

export { expect } from "@playwright/test";

export const test = base.extend({
  page: async ({ page }, runTest) => {
    await runTest(page);
    const context = page.context();
    await Promise.all([
      context.unrouteAll({ behavior: "ignoreErrors" }),
      ...context
        .pages()
        .map((each) => each.unrouteAll({ behavior: "ignoreErrors" })),
    ]);
  },
});
