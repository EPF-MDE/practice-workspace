import type { Locator, Page } from "@playwright/test";
import { signIn, step } from "./path";

export const SCHEMA =
  '<p><img src="/api/course/images/one-number-decides.svg" alt="The Schema"></p>';

const FIRST_STEP = "material";

export async function openStepWith(
  page: Page,
  html: string,
  otherBlocks: object[] = []
): Promise<Locator> {
  await page.route("**/api/competencies/C1", async (route) => {
    const response = await route.fetch();
    const competency = await response.json();
    competency.steps[0] = {
      ...competency.steps[0],
      id: FIRST_STEP,
      blocks: [{ type: "markdown", html }, ...otherBlocks],
    };
    await route.fulfill({ response, json: competency });
  });
  await signIn(page, 1001);
  await page.goto("/competencies/C1");
  return step(page, FIRST_STEP);
}
