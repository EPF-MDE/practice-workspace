import { expect, type Page, test } from "@playwright/test";
import { path, signIn, step, togglePathPanel } from "./helpers/path";

async function openFold(page: Page) {
  await signIn(page, 1001);
  await page.goto("/competencies/C2");
  await togglePathPanel(page);
  const spent = path(page).getByTestId("time-spent");
  await expect(spent).toBeVisible();
  return spent;
}

test("a Step's number in the top bar closes the open fold and shows the Step", async ({
  page,
}) => {
  const spent = await openFold(page);

  await path(page).locator("ol").first().getByRole("link").last().click();

  await expect(spent).toBeHidden();
  await expect(step(page, "closing")).toBeInViewport();
});

test("Escape closes the top bar's fold and leaves the focus on its button", async ({
  page,
}) => {
  const spent = await openFold(page);
  await spent.click();

  await page.keyboard.press("Escape");

  await expect(spent).toBeHidden();
  await expect(path(page).locator("summary")).toBeFocused();
});
