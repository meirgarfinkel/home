// SPDX-License-Identifier: AGPL-3.0-or-later
// homedocs' page in a real browser on a phone-sized screen, served by the real server (serve_for_e2e.py).
import { expect, type Page, test } from "@playwright/test";

async function open(page: Page, name: string) {
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("menuitem", { name }).click();
}

test("the menu has every page (the library is in Settings), and a document can be added", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Menu" }).click();
  for (const name of ["Add documents", "Settings", "Use on your phone"]) {
    await expect(page.getByRole("menuitem", { name })).toBeVisible();
  }
  await expect(page.getByRole("menuitem", { name: "Library" })).toHaveCount(0);
  await page.keyboard.press("Escape");
  await open(page, "Add documents");
  await page.locator('input[type="file"]').setInputFiles({
    name: "Ann Lee notes.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("The lease starts on the first of March."),
  });
  await expect(page.getByText("Ready to search")).toBeVisible();
});

test("a page's own address opens it, and Back goes back", async ({ page }) => {
  await page.goto("/settings");
  await expect(page.getByText("documents ready")).toBeVisible(); // (the library, at the top of Settings)
  await open(page, "Add documents");
  await expect(page.getByRole("heading", { name: "Add documents" })).toBeVisible();
  await page.goBack();
  await expect(page.getByRole("heading", { name: "Folders" })).toBeVisible();
});
