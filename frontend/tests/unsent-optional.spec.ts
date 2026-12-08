import { expect, type Page, test } from "@playwright/test";
import { choose, path, send, signIn, step } from "./helpers/path";

const OPTIONAL = ["what-the-gate-misses", "transfer"];

async function makeOptional(page: Page, competency: string, ids: string[]) {
  await page.route(`**/api/competencies/${competency}`, async (route) => {
    const response = await route.fetch();
    const json = await response.json();
    for (const step of json.steps)
      if (ids.includes(step.id)) step.optional = true;
    await route.fulfill({ response, json });
  });
}

test("two optional Steps left unsent do not grey the closing Step, which is the current one", async ({
  page,
}) => {
  await makeOptional(page, "C2", OPTIONAL);
  await signIn(page, 1021);
  await page.goto("/competencies/C2");
  const closing = path(page).getByTestId("path-closing");
  const current = path(page).locator('[aria-current="step"]');
  await expect(closing).toHaveAttribute("data-greyed", "true");

  const predict = step(page, "predict-the-pipeline");
  await choose(predict, "Change 1: which job fails?", "lint");
  await send(predict);

  for (const id of OPTIONAL)
    await expect(path(page).getByTestId(`path-${id}`)).toHaveAttribute(
      "data-finished",
      "false"
    );
  await expect(closing).toHaveAttribute("data-greyed", "false");
  await expect(current).toHaveAttribute("href", "#closing");
});
