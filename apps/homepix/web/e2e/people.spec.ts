// SPDX-License-Identifier: AGPL-3.0-or-later
// People in a real browser, on the small synthetic library (serve_for_e2e.py): Ann Lee named by hand in three
// photos, three look-alike faces of someone not named yet. Every change made here is undone at the end.
import { expect, test } from "@playwright/test";

test("☰ → People → Who is this? → tick → a name → Undo in the menu brings the group back", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("menuitem", { name: "People" }).click();
  await expect(page.getByRole("link", { name: /Ann Lee/ })).toContainText("3 photos");
  await page.getByRole("link", { name: /Who is this\?/ }).click();
  await expect(page.getByRole("heading", { name: "Someone new?" })).toBeVisible();
  await expect(page.getByRole("button", { name: /^Face \d$/ })).toHaveCount(3);
  await page.getByRole("button", { name: "Face 1" }).click();
  await page.getByRole("button", { name: "Face 2" }).click();
  await page.getByRole("textbox", { name: "Their name" }).fill("Zed Test");
  await page.getByRole("textbox", { name: "Their name" }).press("Enter");
  // the third face is recognized as Zed with the naming: the follow-up asks about it (the least sure), then
  // there's no one left to ask about
  await expect(page.getByRole("heading", { name: "Is this Zed Test?" })).toBeVisible();
  await expect(page.getByRole("button", { name: /^Face \d$/ })).toHaveCount(1);
  await page.getByRole("button", { name: "Skip" }).click();
  await expect(page.getByText("Everyone's been named, or there's no one to ask about yet.")).toBeVisible();
  await page.getByRole("button", { name: "Menu" }).click();
  await expect(page.getByRole("menuitem", { name: "Undo" })).toHaveAccessibleDescription("Named 2 faces Zed Test");
  await page.getByRole("menuitem", { name: "Undo" }).click();
  await expect(page.getByRole("button", { name: /^Face \d$/ })).toHaveCount(3);
});

test("a person's page shows their photos and their faces", async ({ page }) => {
  await page.goto("/people");
  await page.getByRole("link", { name: /Ann Lee/ }).click();
  await expect(page.getByRole("heading", { name: "Ann Lee" })).toBeVisible();
  await expect(page.locator(".hp-tile[data-id]")).toHaveCount(3);
  await page.getByRole("link", { name: "Check all 3" }).click();
  await expect(page.getByText("3 faces. Select the faces that aren't them.")).toBeVisible();
  await expect(page.locator(".hp-face-tile img")).toHaveCount(3);
});
