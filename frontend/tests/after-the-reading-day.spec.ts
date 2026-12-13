import type { Page } from "@playwright/test";
import type { CompetencyPage } from "../src/client";
import { expect, test } from "./helpers/test";
import { closing } from "./helpers/closing";
import { signIn } from "./helpers/path";
import { rewriteResponse } from "./helpers/rewrite";

const READS_A_BRANCH = 1041;

async function offersNoRefresh(page: Page) {
  const panel = page.getByTestId("evidence-panel");
  await expect(panel.getByTestId("evidence-panel-over")).toBeVisible();
  await expect(panel.getByRole("button", { name: "Refresh" })).toHaveCount(0);
  await expect(
    panel.getByRole("button", { name: "My work doesn't show here" })
  ).toBeVisible();
}

test("after the Reading Day the Evidence panel says why and offers no refresh, on the closing step and on the home page", async ({
  page,
}) => {
  await rewriteResponse<CompetencyPage>(
    page,
    "**/api/competencies/C1",
    (competency) => {
      competency.closed = true;
      competency.reading_day_passed = true;
    }
  );
  await signIn(page, READS_A_BRANCH);
  await page.goto("/competencies/C1");
  await expect(closing(page).section).toContainText(
    "The Reading Day has passed"
  );
  await offersNoRefresh(page);

  await page.goto("/");
  await offersNoRefresh(page);
});
