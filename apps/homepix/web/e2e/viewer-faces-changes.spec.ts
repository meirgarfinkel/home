// SPDX-License-Identifier: AGPL-3.0-or-later
// Faces in the viewer, in a real browser, on the small synthetic library (serve_for_e2e.py: Ann Lee named in
// three photos). Every change made here is undone at the end. (Runs after the other browser tests and
// Delete's test, changes.spec.ts: it changes the faces they count, and Undo takes back the last change.)
import { expect, test } from "@playwright/test";

test("Faces shows a box on Ann Lee; a tap offers her photos, Not Ann Lee (undone); the info lists her", async ({
  page,
}) => {
  await page.goto("/people");
  await page.getByRole("link", { name: /Ann Lee/ }).click();
  await page.locator(".hp-tile[data-id]").first().click();
  await expect(page.getByRole("dialog", { name: "Photo" })).toBeVisible();
  await page.getByRole("button", { name: "Faces" }).click();
  const box = page.getByRole("button", { name: "Ann Lee" });
  await expect(box).toBeVisible();
  await expect(page.locator(".hp-facebox__label")).toHaveText("Ann Lee");
  // the box's line stays thin on screen however the photo is scaled
  const line = await box.evaluate((b) => Number.parseFloat(getComputedStyle(b).borderTopWidth));
  const scale = await page.locator(".hp-stage__layer").evaluate((l) => new DOMMatrix(getComputedStyle(l).transform).a);
  expect(line * scale).toBeGreaterThan(1.5);
  expect(line * scale).toBeLessThan(2.5);

  await page.getByRole("button", { name: "Info" }).click();
  await expect(page.getByRole("complementary", { name: "Info" }).getByRole("link", { name: "Ann Lee" })).toBeVisible();
  await page.getByRole("button", { name: "Info" }).click();

  await box.click();
  await page.getByRole("dialog", { name: "Ann Lee" }).getByRole("button", { name: "Not Ann Lee" }).click();
  await expect(page.getByRole("button", { name: "Who is this?" })).toBeVisible();
  // (Undo is in the app's menu, under the viewer, as after Delete: closed, it's there)
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Menu" }).click();
  await expect(page.getByRole("menuitem", { name: "Undo" })).toHaveAccessibleDescription(
    "Took 1 face away from Ann Lee",
  );
  await page.getByRole("menuitem", { name: "Undo" }).click();
  await expect(page.locator(".hp-tile[data-id]")).toHaveCount(3);
  await page.locator(".hp-tile[data-id]").first().click();
  await expect(page.getByRole("button", { name: "Ann Lee" })).toBeVisible(); // (the boxes stay on: remembered)
  await page.getByRole("button", { name: "Ann Lee" }).click();
  await page.getByRole("button", { name: "Ann Lee's photos" }).click();
  await expect(page).toHaveURL(/\/person\/\d+$/);
});
