import type { Locator, Page } from "@playwright/test";
import { signIn, step } from "./path";
import { rewriteResponse } from "./rewrite";

export const SCHEMA =
  '<p><img src="/api/course/images/one-number-decides.svg" alt="The Schema"></p>';

export const FILE = "https://github.com/me/bakery/blob/main/orders.py";

export const QUESTION = {
  type: "field",
  id: "limit",
  kind: "choice",
  label_html: "<p>What is the limit?</p>",
  options: ["Five", "Six"],
};

const FIRST_STEP = "material";

export async function openStepWith(
  page: Page,
  html: string,
  otherBlocks: object[] = []
): Promise<Locator> {
  await rewriteResponse(
    page,
    "**/api/competencies/C1",
    (competency: { steps: object[] }) => {
      competency.steps[0] = {
        ...competency.steps[0],
        id: FIRST_STEP,
        blocks: [{ type: "markdown", html }, ...otherBlocks],
      };
    }
  );
  await signIn(page, 1001);
  await page.goto("/competencies/C1");
  return step(page, FIRST_STEP);
}
