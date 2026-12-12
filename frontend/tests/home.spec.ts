import type { Page } from "@playwright/test";
import { expect, test } from "./helpers/test";
import { closing } from "./helpers/closing";
import { chooser, path, sendFields, signIn, step } from "./helpers/path";
import { studentForThisRun } from "./helpers/student-per-run";

const ADA = 1001;
const GRACE = 1002;
const READS_A_BRANCH = 1041;

const panel = (page: Page) => page.getByTestId("evidence-panel");
const goHome = (page: Page) =>
  path(page).getByRole("link", { name: "Home page" }).click();

function panelsAskedFor(page: Page) {
  const asked: string[] = [];
  page.on("request", (request) => {
    const found = /competencies\/(\w+)\/evidence-panel/.exec(request.url());
    if (found?.[1]) asked.push(found[1]);
  });
  return asked;
}

test("before anything is sent, the home page opens the first Competency, says what will show there, and asks for its Evidence panel only", async ({
  page,
}) => {
  const asked = panelsAskedFor(page);
  await signIn(page, GRACE);

  for (const competency of ["C1", "C2", "C3"])
    await expect(chooser(page, competency)).toContainText("Nothing sent yet");
  await expect(chooser(page, "C1")).toHaveAttribute("aria-expanded", "true");
  await expect(chooser(page, "C2")).toHaveAttribute("aria-expanded", "false");
  await expect(
    page.getByRole("link", { name: "Open the path, 40 minutes" })
  ).toHaveAttribute("href", "/competencies/C1");
  await expect(panel(page).getByTestId("evidence-panel-project")).toHaveText(
    "grace-cedar/skywatch"
  );
  await expect(page.getByTestId("home-transfer")).toContainText("Not sent yet");
  await expect(page.getByTestId("home-plan")).toContainText(
    "It fills as you send your Self-assessment"
  );
  expect(asked).toEqual(["C1"]);
});

test("the home page opens on the Competency just left, with the Transfer and the Evidence Plan sent", async ({
  page,
}, testInfo) => {
  await signIn(page, studentForThisRun(ADA, testInfo));
  await page.goto("/competencies/C3");
  await sendFields(step(page, "transfer"), {
    project: "https://github.com/ada/engine",
  });
  const close = closing(page);
  await close.rate("C3.a", "I understand");
  await close.sendSelfAssessment.click();
  await expect(close.section.getByTestId("sa-sent")).toContainText("Version 1");

  await goHome(page);

  await expect(chooser(page, "C3")).toHaveAttribute("aria-expanded", "true");
  await expect(chooser(page, "C3")).toContainText(
    "Transfer sent, Evidence Plan not sent yet"
  );
  await expect(page.getByTestId("home-transfer")).toContainText(
    "https://github.com/ada/engine"
  );
  const plan = page.getByTestId("home-plan");
  await expect(plan).toContainText("C3.a (Basic), I understand");
  await expect(plan).toContainText("not sent yet");

  await plan.getByRole("link").click();
  await expect(close.section).toBeInViewport();
  await close.plan.fill("Show my own ranking.");
  await close.example.fill("The ranking in my README.");
  await close.confirm.click();
  await expect(close.section.getByTestId("plan-sent")).toBeVisible();
  await goHome(page);

  await expect(chooser(page, "C3")).toContainText(
    "Transfer sent, Evidence Plan confirmed"
  );
  await expect(plan).toContainText("Show my own ranking.");

  await page.reload();
  await expect(chooser(page, "C3")).toHaveAttribute("aria-expanded", "true");
  await chooser(page, "C1").click();
  await expect(chooser(page, "C3")).toHaveAttribute("aria-expanded", "false");
  await expect(plan).not.toContainText("Show my own ranking.");
});

test("the home page's Evidence panel sums the Repository reading up by point, and links to the closing step for the detail", async ({
  page,
}) => {
  await signIn(page, READS_A_BRANCH);
  await chooser(page, "C2").click();

  const summary = panel(page).getByTestId("evidence-panel-summary");
  await expect(summary).toContainText("Found on 1 of 3 points: C2.c.");
  await expect(summary).toContainText("Received from the course on C2.a.");
  await expect(summary).toContainText("Nothing found yet on C2.b.");
  await expect(summary).toContainText("Also found, beyond these points: C2.d.");
  await expect(panel(page).getByTestId("reading-C2.c")).toHaveCount(0);
  await expect(
    panel(page).getByRole("button", { name: "Refresh" })
  ).toBeVisible();

  await summary.getByRole("link", { name: /See it point by point/ }).click();
  await expect(closing(page).section).toBeInViewport();
  await expect(
    closing(page).section.getByTestId("reading-C2.c")
  ).toHaveAttribute("data-status", "found");
});

test("“My work doesn't show here” sends a question from the home page, kept at the closing Step", async ({
  page,
}) => {
  const asked = "My pull request 4 is missing.";
  await signIn(page, ADA);
  await chooser(page, "C2").click();
  await panel(page)
    .getByRole("button", { name: "My work doesn't show here" })
    .click();

  const question = panel(page).getByRole("textbox", {
    name: "Your question on Close C2",
  });
  await expect(question).toBeFocused();
  await question.fill(asked);
  await panel(page).getByRole("button", { name: "Send my question" }).click();

  await expect(
    panel(page).getByRole("list", { name: "Your questions" })
  ).toContainText(asked);
  await expect(question).toHaveValue("");

  await page.goto("/competencies/C2");
  const kept = step(page, "closing");
  await kept.getByText("Ask the Instructor a question").click();
  await expect(
    kept.getByRole("list", { name: "Your questions" })
  ).toContainText(asked);
});

test("the Evidence panels are asked for one at a time, so that a first reading of the Evidence Project is not started twice", async ({
  page,
}) => {
  const asked = panelsAskedFor(page);
  let release = () => {};
  const released = new Promise<void>((done) => {
    release = done;
  });
  await page.route("**/api/competencies/C1/evidence-panel", async (route) => {
    await released;
    await route.continue();
  });
  await signIn(page, GRACE);
  await expect.poll(() => asked).toEqual(["C1"]);

  await chooser(page, "C2").click();
  await expect(panel(page)).toContainText("Reading your Evidence Project…");
  expect(asked).toEqual(["C1"]);
  release();

  await expect(panel(page).getByTestId("evidence-panel-project")).toBeVisible();
  expect(asked).toEqual(["C1", "C2"]);
});
