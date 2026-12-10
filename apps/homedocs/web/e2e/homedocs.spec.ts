// SPDX-License-Identifier: AGPL-3.0-or-later
// homedocs' page in a real browser on a phone-sized screen, served by the real server (serve_for_e2e.py).
import { expect, test } from "@playwright/test";

test("the pages are there, one tab each, and a document can be added", async ({ page }) => {
  await page.goto("/");
  const tabs = page.getByRole("navigation", { name: "Pages" });
  for (const name of ["Ask", "Add documents", "Library", "Settings"]) {
    await expect(tabs.getByRole("button", { name, exact: true })).toBeVisible();
  }
  await tabs.getByRole("button", { name: "Add documents", exact: true }).click();
  await page.locator('input[type="file"]').setInputFiles({
    name: "Ann Lee notes.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("The lease starts on the first of March."),
  });
  await expect(page.getByText("Ready to search")).toBeVisible();
});

test("the library lists what's there", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("navigation", { name: "Pages" }).getByRole("button", { name: "Library", exact: true }).click();
  await expect(page.getByText("documents ready")).toBeVisible();
});
