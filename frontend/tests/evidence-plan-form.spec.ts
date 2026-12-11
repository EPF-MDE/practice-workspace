import { expect, type Page, test } from "@playwright/test";
import { closing } from "./helpers/closing";
import { LINK, signIn } from "./helpers/path";

const CLOSE = "**/api/competencies/C1/close";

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

test("while a confirmation runs, the form says so and sends it once", async ({
  page,
}) => {
  let release = () => {};
  const released = new Promise<void>((done) => {
    release = done;
  });
  await page.route(CLOSE, async (route) => {
    await released;
    await route.fulfill({ status: 503, json: { detail: "Try later." } });
  });
  const sent = countCloses(page);
  await signIn(page, 1032);
  await page.goto("/competencies/C1");
  const close = closing(page);
  await close.rate("C1.a", "I understand");
  await expect(close.plan).toHaveValue(/C1\.a/);
  await close.example.fill("My README, line 3.");

  await close.confirm.dblclick();
  await expect(close.section.getByRole("status")).toContainText(
    "Confirming… this can take a minute"
  );
  await expect(close.confirm).toBeDisabled();
  expect(sent).toHaveLength(1);
  release();
});

test("after a reload, the page reads from the server that a confirmation runs, and shows the plan once stored", async ({
  page,
}) => {
  let running = true;
  await page.route("**/api/competencies/C3", async (route) => {
    const response = await route.fetch();
    const json = await response.json();
    await route.fulfill({
      response,
      json: running
        ? { ...json, confirmation: { state: "running", message: null } }
        : json,
    });
  });
  await signIn(page, 1031);
  await page.goto("/competencies/C3");
  const close = closing(page);
  await close.rate("C3.a", "I understand");
  await close.sendSelfAssessment.click();
  await expect(close.section.getByTestId("sa-sent")).toContainText("Version 1");
  await close.example.fill("My README, line 3.");

  await page.reload();
  await expect(close.section.getByRole("status")).toContainText(
    "being confirmed"
  );
  await expect(close.confirm).toBeDisabled();

  const confirmed = await page.request.post("/api/competencies/C3/close", {
    data: {
      text: await close.plan.inputValue(),
      example: "My README, line 3.",
      drafted: true,
    },
  });
  expect(confirmed.ok()).toBe(true);
  running = false;

  await expect(close.section.getByTestId("plan-sent")).toContainText(
    "Version 1 confirmed"
  );
  await expect(close.section.getByRole("status")).toHaveCount(0);
});

test("a confirmation that failed before a reload gives its message back, with Confirm", async ({
  page,
}) => {
  await page.route("**/api/competencies/C1", async (route) => {
    const response = await route.fetch();
    await route.fulfill({
      response,
      json: {
        ...(await response.json()),
        confirmation: { state: "failed", message: "GitHub did not answer." },
      },
    });
  });
  await signIn(page, 1032);
  await page.goto("/competencies/C1");
  const close = closing(page);
  await close.rate("C1.a", "I understand");
  await close.example.fill("My README, line 3.");

  await expect(close.section.getByRole("alert")).toHaveText(
    "GitHub did not answer."
  );
  await expect(close.confirm).toBeEnabled();
});

test("a second tab's confirmation, refused while the first runs, shows it running", async ({
  page,
}) => {
  let running = false;
  await page.route(CLOSE, (route) => {
    running = true;
    return route.fulfill({
      status: 409,
      json: { detail: "Your Evidence Plan is already being confirmed." },
    });
  });
  await page.route("**/api/competencies/C1", async (route) => {
    const response = await route.fetch();
    const json = await response.json();
    await route.fulfill({
      response,
      json: running
        ? { ...json, confirmation: { state: "running", message: null } }
        : json,
    });
  });
  await signIn(page, 1031);
  await page.goto("/competencies/C1");
  const close = closing(page);
  await close.rate("C1.a", "I understand");
  await expect(close.plan).toHaveValue(/C1\.a/);
  await close.example.fill("My README, line 3.");
  await close.confirm.click();

  await expect(close.section.getByRole("status")).toContainText(
    "being confirmed"
  );
  await expect(close.section.getByRole("alert")).toHaveCount(0);
  await expect(close.confirm).toBeDisabled();
});

test("an empty plan, every rated point at the top level, asks where each shows and cannot be confirmed", async ({
  page,
}) => {
  await signIn(page, 1031);
  await page.goto("/competencies/C1");
  const close = closing(page);
  await close.rate("C1.d", "I have done it");
  await close.link("C1.d", LINK);
  await close.example.fill("My README, line 3.");

  await expect(close.plan).toHaveValue("");
  const ask = close.section.getByTestId("plan-empty");
  await expect(ask).toContainText("I have done it");
  await expect(ask).toContainText("C1.d");
  await expect(close.confirm).toBeDisabled();

  await close.plan.fill(`C1.d: ${LINK}`);
  await expect(ask).toHaveCount(0);
  await expect(close.confirm).toBeEnabled();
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
