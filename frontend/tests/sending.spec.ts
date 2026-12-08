import { expect, test } from "@playwright/test";
import { openStepWith } from "./helpers/material";

const QUESTION = {
  type: "field",
  id: "limit",
  kind: "choice",
  label_html: "<p>What is the limit?</p>",
  options: ["Five", "Six"],
};

test("a Send in progress says so until the workspace answers, and a failed one says why", async ({
  page,
}) => {
  let answer = () => {};
  const held = new Promise<void>((resolve) => {
    answer = resolve;
  });
  await page.route("**/answer", async (route) => {
    await held;
    await route.fulfill({ status: 503, json: { detail: "Try later." } });
  });
  const section = await openStepWith(page, "<p>Choose.</p>", [QUESTION]);
  await section.getByRole("radio", { name: "Five" }).check();
  const progress = section.getByRole("status");
  await expect(progress).toBeEmpty();
  const send = section.getByRole("button", { name: "Send my answer" });
  const sending = section.getByRole("button", { name: "Sending…" });
  const spinner = section.locator("button svg.lucide-loader-circle");
  await expect(spinner).toHaveCount(0);
  await send.scrollIntoViewIfNeeded();
  const atRest = await send.boundingBox();

  await send.click();
  await expect(progress).toHaveText("Sending…");
  await expect(sending).toBeDisabled();
  await expect(spinner).toBeVisible();
  await expect(spinner).toHaveCSS("animation-name", "spin");
  expect(await sending.boundingBox()).toEqual(atRest);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(spinner).toBeVisible();
  await expect(spinner).toHaveCSS("animation-name", "none");
  await expect(section.getByRole("alert")).toHaveCount(0);

  answer();
  await expect(section.getByRole("alert")).toHaveText("Try later.");
  await expect(progress).toBeEmpty();
  await expect(spinner).toHaveCount(0);
  await expect(send).toBeEnabled();
});
