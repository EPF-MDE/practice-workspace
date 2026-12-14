import type { Page } from "@playwright/test";
import { expect, test } from "./helpers/test";
import { closing } from "./helpers/closing";
import { LINK, signIn } from "./helpers/path";
import { studentForThisRun } from "./helpers/student-per-run";

const CLOSE = "**/api/competencies/C1/close";
const CONFIRMS_AN_EMPTY_PLAN = 1081;

function countCloses(page: Page) {
  const sent: string[] = [];
  page.on("request", (request) => {
    if (request.method() === "POST" && request.url().endsWith("/C1/close"))
      sent.push(request.url());
  });
  return sent;
}

test("a refused confirmation says why, next to the button", async ({
  page,
}) => {
  await page.route(CLOSE, (route) =>
    route.fulfill({
      status: 409,
      json: { detail: "Send your Self-assessment first." },
    })
  );
  await signIn(page, 1031);
  await page.goto("/competencies/C1");
  const close = closing(page);
  await close.rate("C1.a", "I understand");
  await expect(close.plan).toHaveValue(/C1\.a/);
  await close.example.fill("My README, line 3.");
  await close.confirm.click();

  await expect(close.section.getByRole("alert")).toHaveText(
    "Send your Self-assessment first."
  );
  await expect(close.confirm).toBeEnabled();
});

type Confirmation = { state: "running" | "failed"; message: string | null };

async function confirmationOnTheServer(page: Page) {
  let confirmation: Confirmation | null = null;
  await page.route("**/api/competencies/C1", async (route) => {
    if (confirmation === null) return route.fallback();
    const response = await route.fetch();
    await route.fulfill({
      response,
      json: { ...(await response.json()), confirmation },
    });
  });
  return (next: Confirmation | null) => {
    confirmation = next;
  };
}

async function readyToConfirm(page: Page, studentId: number) {
  await signIn(page, studentId);
  await page.goto("/competencies/C1");
  const close = closing(page);
  await close.rate("C1.a", "I understand");
  await expect(close.plan).toHaveValue(/C1\.a/);
  await close.example.fill("My README, line 3.");
  return close;
}

test("while a confirmation runs, the form sends it once and, after a reload, reads it running on the server until the plan is stored", async ({
  page,
}, testInfo) => {
  const setConfirmation = await confirmationOnTheServer(page);
  await page.route(CLOSE, () => {
    setConfirmation({ state: "running", message: null });
  });
  const sent = countCloses(page);
  const close = await readyToConfirm(page, studentForThisRun(1033, testInfo));
  await close.sendSelfAssessment.click();
  await expect(close.section.getByTestId("sa-sent")).toContainText("Version 1");

  await close.confirm.dblclick();
  await expect(close.section.getByRole("status")).toContainText(
    "Confirming… this can take a minute"
  );
  await expect(close.confirm).toBeDisabled();
  expect(sent).toHaveLength(1);

  await page.reload();
  await expect(close.section.getByRole("status")).toContainText(
    "Your confirmation is running"
  );
  await expect(close.confirm).toBeDisabled();
  expect(sent).toHaveLength(1);

  const stored = await page.request.post("/api/competencies/C1/close", {
    data: {
      text: "C1.a: my plan.",
      example: "My README, line 3.",
      drafted: false,
    },
  });
  expect(stored.ok()).toBe(true);
  setConfirmation(null);

  await expect(close.section.getByTestId("plan-sent")).toContainText(
    "Version 1 confirmed"
  );
  await expect(close.plan).toHaveValue("C1.a: my plan.");
  await expect(close.section.getByRole("status")).toHaveCount(0);
  expect(sent).toHaveLength(1);
});

test("a confirmation refused because another tab's runs shows it running, with no error", async ({
  page,
}) => {
  const setConfirmation = await confirmationOnTheServer(page);
  await page.route(CLOSE, (route) => {
    setConfirmation({ state: "running", message: null });
    return route.fulfill({
      status: 409,
      json: {
        detail: "A confirmation of this Evidence Plan is already running.",
      },
    });
  });
  const close = await readyToConfirm(page, 1031);

  await close.confirm.click();

  await expect(close.section.getByRole("status")).toContainText(
    "Your confirmation is running"
  );
  await expect(close.section.getByRole("alert")).toHaveCount(0);
  await expect(close.confirm).toBeDisabled();
});

test("after a reload, a confirmation that failed on the server says why and Confirm comes back", async ({
  page,
}) => {
  const setConfirmation = await confirmationOnTheServer(page);
  setConfirmation({ state: "failed", message: "GitHub did not answer." });
  const close = await readyToConfirm(page, 1031);

  await expect(close.section.getByRole("alert")).toHaveText(
    "GitHub did not answer."
  );
  await expect(close.confirm).toBeEnabled();
});

test("an empty plan, every rated point at the top level, says why it is empty and is confirmed", async ({
  page,
}, testInfo) => {
  await signIn(page, studentForThisRun(CONFIRMS_AN_EMPTY_PLAN, testInfo));
  await page.goto("/competencies/C1");
  const close = closing(page);
  await close.rate("C1.d", "I have done it");
  await close.link("C1.d", LINK);

  await expect(close.plan).toHaveValue("");
  await expect(close.section.getByTestId("plan-all-done")).toContainText(
    "I have done it"
  );
  await expect(close.section.getByTestId("plan-empty")).toHaveCount(0);
  await expect(close.confirm).toBeDisabled();
  await close.example.fill("My README, line 3.");
  await expect(close.confirm).toBeEnabled();

  await close.sendSelfAssessment.click();
  await expect(close.section.getByTestId("sa-sent")).toContainText("Version 1");
  await close.confirm.click();

  await expect(close.section.getByTestId("plan-sent")).toContainText(
    "Version 1 confirmed"
  );
  await expect(close.plan).toHaveValue("");
});

test("an emptied plan, with a rated point below the top level, asks where each point at the top level shows and cannot be confirmed", async ({
  page,
}) => {
  await signIn(page, 1031);
  await page.goto("/competencies/C1");
  const close = closing(page);
  await close.rate("C1.a", "I understand");
  await close.rate("C1.d", "I have done it");
  await close.link("C1.d", LINK);
  await expect(close.plan).toHaveValue(/C1\.a/);
  await close.example.fill("My README, line 3.");

  await close.plan.fill("");

  const ask = close.section.getByTestId("plan-empty");
  await expect(ask).toContainText("C1.d");
  await expect(close.section.getByTestId("plan-all-done")).toHaveCount(0);
  await expect(close.confirm).toBeDisabled();
});

test("a blank plan kept in the browser does not hide the draft after a reload", async ({
  page,
}) => {
  await signIn(page, 1032);
  await page.evaluate(() => {
    localStorage.setItem(
      "practice-workspace:1032:C1:levels",
      JSON.stringify({ "C1.a": { level: "understand", link: "" } })
    );
    localStorage.setItem(
      "practice-workspace:1032:C1:plan",
      JSON.stringify(" \n")
    );
  });
  await page.goto("/competencies/C1");
  const close = closing(page);

  await expect(close.plan).toHaveValue(/C1\.a/);
});
