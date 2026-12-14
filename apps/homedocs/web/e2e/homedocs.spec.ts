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

test("a question with two parts gets each part's quote and a written answer", async ({ page }) => {
  await page.goto("/");
  await open(page, "Add documents");
  await page.locator('input[type="file"]').setInputFiles([
    { name: "Lease.txt", mimeType: "text/plain", buffer: Buffer.from("The lease starts on the first of March.") },
    { name: "Wifi.txt", mimeType: "text/plain", buffer: Buffer.from("The router password is on the sticker.") },
  ]);
  await expect(page.getByText(/^(Ready to search|Already here)$/)).toHaveCount(2); // (a rerun keeps its data)
  await page.goto("/");
  await page.getByRole("searchbox").fill("When does the lease start, and where is the router password?");
  await page.getByRole("button", { name: "Ask" }).click();
  await expect(page.getByText("In short")).toBeVisible();
  await expect(page.getByText("(not found in your documents)")).toBeVisible();
  await expect(page.getByText("The router password is on the sticker.")).toBeVisible();
  await expect(page.getByText("The lease starts on the first of March.").first()).toBeVisible();
  await expect(page.getByRole("button", { name: "New conversation" })).toBeVisible();
});

test("the question field stays at the bottom of the window, before and after an answer", async ({ page }) => {
  await page.goto("/");
  const field = page.getByRole("searchbox");
  const bottomGap = async () => {
    const box = await field.boundingBox();
    const height = page.viewportSize()?.height ?? 0;
    return height - ((box?.y ?? 0) + (box?.height ?? 0));
  };
  const before = await bottomGap();
  expect(before).toBeLessThan(80);
  await field.fill("When does the lease start?");
  await page.getByRole("button", { name: "Ask" }).click();
  await expect(page.getByText("In short")).toBeVisible();
  expect(Math.abs((await bottomGap()) - before)).toBeLessThan(2);
});

test("the theme is chosen in Settings and kept", async ({ page }) => {
  await page.goto("/settings");
  await page.getByRole("radio", { name: "Dark" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "night");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "night");
});
