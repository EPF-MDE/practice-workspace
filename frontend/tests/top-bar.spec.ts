import type { Page } from "@playwright/test";
import { expect, test } from "./helpers/test";
import { path, signIn, step } from "./helpers/path";
import { rewriteResponse } from "./helpers/rewrite";

const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const MINUTES: Record<string, number> = { C1: 30, C2: 25, C3: 20 };

async function giveMinutes(page: Page) {
  await rewriteResponse(
    page,
    "**/api/course",
    (course: { competencies: { id: string; minutes?: number }[] }) => {
      for (const competency of course.competencies)
        competency.minutes = MINUTES[competency.id];
    }
  );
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

test("back on a Path after more than 2 hours away, the time spent restarts from zero", async ({
  page,
}) => {
  await open(page);
  await expect(spent(page)).toHaveText("0 of 25 min");
  await page.clock.runFor(10 * MINUTE);
  await expect(spent(page)).toHaveText("10 of 25 min");

  await page.goto("/");
  await page.clock.runFor(2 * HOUR + MINUTE);
  await page.goto("/competencies/C2");
  await expect(spent(page)).toHaveText("0 of 25 min");

  await page.clock.runFor(5 * MINUTE);
  await page.reload();
  await expect(spent(page)).toHaveText("5 of 25 min");
});

test("back on a Path after a shorter break, the time spent goes on", async ({
  page,
}) => {
  await open(page);
  await expect(spent(page)).toHaveText("0 of 25 min");
  await page.clock.runFor(90 * MINUTE);
  await expect(spent(page)).toHaveText("90 of 25 min, 65 min over");

  await page.goto("/");
  await page.clock.runFor(100 * MINUTE);
  await page.goto("/competencies/C2");

  await expect(spent(page)).toHaveText("190 of 25 min, 165 min over");
});

test("a Path open for more than 2 hours keeps its time spent, there and in a second tab", async ({
  page,
  context,
}) => {
  await open(page);
  await expect(spent(page)).toHaveText("0 of 25 min");
  await page.clock.runFor(3 * HOUR);
  await expect(spent(page)).toHaveText("180 of 25 min, 155 min over");

  const second = await context.newPage();
  await giveMinutes(second);
  await second.goto("/competencies/C2");
  await expect(spent(second)).toHaveText("180 of 25 min, 155 min over");

  await page.reload();
  await expect(spent(page)).toHaveText("180 of 25 min, 155 min over");
});

test("a Path left open while the computer sleeps keeps its time spent", async ({
  page,
}) => {
  await open(page);
  await expect(spent(page)).toHaveText("0 of 25 min");

  await page.clock.fastForward(3 * HOUR);
  await expect(spent(page)).toHaveText("180 of 25 min, 155 min over");

  await page.reload();
  await expect(spent(page)).toHaveText("180 of 25 min, 155 min over");
});

for (const { age, shown } of [
  { age: 3 * HOUR, shown: "0 of 25 min" },
  { age: HOUR, shown: "60 of 25 min, 35 min over" },
])
  test(`a browser that kept only the Path's start, ${age / HOUR} h ago, shows ${shown}`, async ({
    page,
  }) => {
    await page.clock.install();
    await giveMinutes(page);
    await signIn(page, 1001);
    await page.evaluate(
      (ago) =>
        localStorage.setItem(
          "practice-workspace:1001:C2:started",
          JSON.stringify(Date.now() - ago)
        ),
      age
    );

    await page.goto("/competencies/C2");

    await expect(spent(page)).toHaveText(shown);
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
