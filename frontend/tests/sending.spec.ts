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

  await section.getByRole("button", { name: "Send my answer" }).click();
  await expect(progress).toHaveText("Sending…");
  await expect(section.getByRole("alert")).toHaveCount(0);

  answer();
  await expect(section.getByRole("alert")).toHaveText("Try later.");
  await expect(progress).toBeEmpty();
});
