import { expect, type Page, test } from "@playwright/test";
import { path, signIn, step } from "./helpers/path";

const MINUTE = 60_000;
const MINUTES: Record<string, number> = { C1: 30, C2: 25, C3: 20 };

async function giveMinutes(page: Page) {
  await page.route("**/api/course", async (route) => {
    const response = await route.fetch();
    const course = await response.json();
    for (const competency of course.competencies)
      competency.minutes = MINUTES[competency.id];
    await route.fulfill({ response, json: course });
  });
}

async function open(page: Page, competency = "C2") {
  await page.clock.install();
  await giveMinutes(page);
  await signIn(page, 1001);
  await page.goto(`/competencies/${competency}`);
}

const spent = (page: Page) => path(page).getByTestId("time-spent");
const filled = (page: Page, id: string) =>
  path(page)
    .getByTestId(`path-${id}`)
    .getByTestId("passed")
    .evaluate((bar) => {
      const track = bar.parentElement?.getBoundingClientRect().width ?? 0;
      return Math.round((100 * bar.getBoundingClientRect().width) / track);
    });

test("each Step's start and end are on the session's clock, from the minutes the Course gives each Competency", async ({
  page,
}) => {
  await open(page);

  const read = path(page).getByTestId("path-read-the-pipeline");
  await expect(read.getByText("0:30–0:35")).toBeVisible();
  await expect(
    path(page).getByTestId("path-predict-the-pipeline").getByText("0:35–0:45")
  ).toBeVisible();
  await expect(path(page).getByTestId("path-closing")).toContainText("0:55");
  await expect(read.getByRole("link")).toHaveAttribute(
    "title",
    "Read the pipeline, 0:30–0:35"
  );
});

test("on a narrow screen, the top bar shows each Step's start alone and leaves the page no wider", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await open(page, "C1");

  const read = path(page).getByTestId("path-read-the-scenario");
  await expect(read.getByText("0:00")).toBeVisible();
  await expect(read.getByText("–0:05", { exact: true })).toBeHidden();
  await expect(spent(page)).toBeInViewport({ ratio: 1 });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth)
  ).toBeLessThanOrEqual(390);
});

test("the bar moves forward with the time spent, across the Steps' boxes", async ({
  page,
}) => {
  await open(page);
  await expect(spent(page)).toHaveText("0 of 25 min");

  await page.clock.runFor(10 * MINUTE);

  await expect(spent(page)).toHaveText("10 of 25 min");
  await expect.poll(() => filled(page, "read-the-pipeline")).toBe(100);
  await expect.poll(() => filled(page, "predict-the-pipeline")).toBe(50);
  await expect.poll(() => filled(page, "what-the-gate-misses")).toBe(0);
});

test("past the Competency's minutes, the top bar says how many minutes over", async ({
  page,
}) => {
  await open(page);
  await expect(spent(page)).toHaveText("0 of 25 min");

  await page.clock.runFor(34 * MINUTE);

  await expect(spent(page)).toHaveText("34 of 25 min, 9 min over");
  await expect.poll(() => filled(page, "closing")).toBe(100);
});

test("a Step's box in the top bar shows the Step", async ({ page }) => {
  await open(page);

  await path(page).getByTestId("path-closing").getByRole("link").click();

  await expect(step(page, "closing")).toBeInViewport();
});

test("the top bar links to the home page", async ({ page }) => {
  await open(page);

  await path(page).getByRole("link", { name: "Home page" }).click();

  await expect(page).toHaveURL(/\/$/);
});
