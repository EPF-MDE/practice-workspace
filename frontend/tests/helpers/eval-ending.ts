import type { Locator, Page } from "@playwright/test";
import { expect } from "./test";

const I_CAN = "rank two errors by the people they stop";

export async function chooseFinishAndSend(student: Page, choice: Locator) {
  await choice.getByRole("button", { name: "Choose this answer" }).click();
  const send = student.getByRole("button", { name: "Send my sentence" });
  await expect(student.getByLabel("I can")).toBeFocused();
  await expect(send).toBeDisabled();
  await student.getByLabel("I can").fill(I_CAN);
  await student.reload();
  await expect(student.getByLabel("I can")).toHaveValue(I_CAN);
  await send.click();
}

export async function theLastScreen(student: Page, proof: string) {
  const end = student.getByTestId("eval-end");
  await expect(end.getByRole("heading")).toHaveText(`I can ${I_CAN}`);
  await expect(end.getByRole("figure")).toContainText(proof);
  await expect(student.getByTestId("eval-choice")).toHaveCount(0);
  await expect(end.getByRole("button")).toHaveCount(0);
  await student.reload();
  await expect(end.getByRole("heading")).toHaveText(`I can ${I_CAN}`);
}
