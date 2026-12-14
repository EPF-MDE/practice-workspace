import { expect, test } from "./helpers/test";
import { choose, path, send, signIn, step } from "./helpers/path";
import { rewriteResponse } from "./helpers/rewrite";
import { studentForThisRun } from "./helpers/student-per-run";

const OPTIONAL = ["what-the-gate-misses", "transfer"];

test("two optional Steps left unsent do not grey the closing Step, which is the current one", async ({
  page,
}, testInfo) => {
  await rewriteResponse(
    page,
    "**/api/competencies/C2",
    (competency: { steps: { id: string; optional: boolean }[] }) => {
      for (const served of competency.steps)
        if (OPTIONAL.includes(served.id)) served.optional = true;
    }
  );
  await signIn(page, studentForThisRun(1021, testInfo));
  await page.goto("/competencies/C2");
  const closing = path(page).getByTestId("path-closing");
  const current = path(page).locator('[aria-current="step"]');
  await expect(closing).toHaveAttribute("data-greyed", "true");

  const predict = step(page, "predict-the-pipeline");
  await choose(predict, "Change 1: which job fails?", "lint");
  await choose(predict, "Change 1: can its pull request merge?", "no");
  await choose(predict, "Change 2: which job fails?", "test");
  await choose(predict, "Change 2: can its pull request merge?", "no");
  await send(predict);

  for (const id of OPTIONAL)
    await expect(path(page).getByTestId(`path-${id}`)).toHaveAttribute(
      "data-finished",
      "false"
    );
  await expect(closing).toHaveAttribute("data-greyed", "false");
  await expect(current).toHaveAttribute("href", "#closing");
});
