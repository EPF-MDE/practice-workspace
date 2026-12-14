import type { Page } from "@playwright/test";
import { expect, test } from "./helpers/test";
import {
  DRAWING_WITH_THE_MOUSE,
  drawChain,
  expectChainKept,
  shapesOfChain,
} from "./helpers/draw";
import { path, signIn, step } from "./helpers/path";
import { studentForThisRun } from "./helpers/student-per-run";

const STUDENTS = [
  { id: 1021, group: "Willow", checkPoints: 3 },
  { id: 1022, group: "Cedar", checkPoints: 4 },
];
const CHAIN = ["Start", "Front door", "Queue", "Worker", "Store", "Reply"];

for (const student of STUDENTS) {
  test(
    `${student.group}: the redraw is kept while drawing, sent, then compared with the Reference Drawing`,
    { tag: DRAWING_WITH_THE_MOUSE },
    async ({ page, browser }, testInfo) => {
      const studentId = studentForThisRun(student.id, testInfo);
      await signIn(page, studentId);
      await page.goto("/competencies/C1");
      await drawAndReload(page);

      const redraw = step(page, "redraw");
      const [response] = await Promise.all([
        page.waitForResponse(
          (answer) =>
            answer.url().endsWith("/steps/redraw/drawing") &&
            answer.request().method() === "POST"
        ),
        redraw.getByRole("button", { name: "Send my drawing" }).click(),
      ]);
      const sent = await response.json();
      expect(sent.reference.check_points).toHaveLength(student.checkPoints);
      testInfo.annotations.push({
        type: "drawing sizes",
        description: `${CHAIN.length} boxes, ${CHAIN.length - 1} arrows: PNG ${sent.png_bytes} bytes, snapshot ${sent.snapshot_bytes} bytes`,
      });
      await compare(page, student.checkPoints);

      const other = await browser.newContext();
      const elsewhere = await other.newPage();
      await signIn(elsewhere, studentId);
      await elsewhere.goto("/competencies/C1");
      await expect(
        step(elsewhere, "redraw")
          .getByRole("figure", { name: "Your drawing" })
          .locator(".tl-shape")
      ).toHaveCount(shapesOfChain(CHAIN));
      await other.close();
    }
  );
}

async function drawAndReload(page: Page) {
  const redraw = step(page, "redraw");
  const example = redraw.getByRole("figure", { name: "Example Drawing" });
  await expect(example.locator(".tl-shape").first()).toBeVisible();
  await expect(redraw.getByTestId("reference-locked")).toBeVisible();
  await expect(redraw.getByTestId("reference-drawing")).toHaveCount(0);

  const canvas = redraw.getByRole("figure", { name: "Your drawing" });
  await drawChain(page, canvas.locator(".tl-canvas"), CHAIN);
  const shapes = canvas.locator(".tl-shape");
  await expect(shapes).toHaveCount(shapesOfChain(CHAIN));
  await expect(canvas.getByText("Worker")).toBeVisible();
  await expectChainKept(page, { competency: "C1", step: "redraw" }, CHAIN);
  await page.reload();
  await expect(shapes).toHaveCount(shapesOfChain(CHAIN));
  await expect(redraw.getByTestId("reference-locked")).toBeVisible();
}

async function compare(page: Page, checkPoints: number) {
  const redraw = step(page, "redraw");
  const reference = redraw.getByTestId("reference-drawing");
  await expect(
    reference
      .getByRole("figure", { name: "Reference Drawing" })
      .locator(".tl-shape")
      .first()
  ).toBeVisible();
  await expect(redraw.getByTestId("drawing-sent")).toContainText("Version 1");
  await expect(path(page).getByTestId("path-redraw")).toHaveAttribute(
    "data-finished",
    "true"
  );

  const boxes = reference.getByRole("checkbox");
  await expect(boxes).toHaveCount(checkPoints);
  await boxes.first().check();
  await page.reload();
  await expect(boxes.first()).toBeChecked();
  await expect(boxes.nth(1)).not.toBeChecked();

  await redraw.getByRole("button", { name: "Send my new version" }).click();
  await expect(redraw.getByTestId("drawing-sent")).toContainText("Version 2");
}
