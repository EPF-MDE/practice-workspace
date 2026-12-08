import { expect, test } from "@playwright/test";
import { choose, path, send, signIn, step } from "./helpers/path";
import { rewriteResponse } from "./helpers/rewrite";

const OPTIONAL = ["what-the-gate-misses", "transfer"];

test("two optional Steps left unsent do not grey the closing Step, which is the current one", async ({
  page,
}) => {
  await rewriteResponse(
    page,
    "**/api/competencies/C2",
    (competency: { steps: { id: string; optional: boolean }[] }) => {
      for (const served of competency.steps)
        if (OPTIONAL.includes(served.id)) served.optional = true;
    }
  );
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
