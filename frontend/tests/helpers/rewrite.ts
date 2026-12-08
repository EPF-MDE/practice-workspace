import type { Page } from "@playwright/test";

export async function rewriteResponse<T>(
  page: Page,
  url: string,
  edit: (json: T) => void
) {
  await page.route(url, async (route) => {
    const response = await route.fetch();
    const json: T = await response.json();
    edit(json);
    await route.fulfill({ response, json });
  });
}
