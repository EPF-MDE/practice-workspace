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

test("while a confirmation runs, the form says so and sends it once, a reload included", async ({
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

  await page.reload();
  await expect(close.section.getByRole("status")).toContainText(
    "may still be running"
  );
  await expect(close.confirm).toBeDisabled();
  expect(sent).toHaveLength(1);
  release();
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
