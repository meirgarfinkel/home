// SPDX-License-Identifier: AGPL-3.0-or-later
// Selecting in the timeline: Ctrl-click two, the selection bar takes the top bar's place, Delete moves both to the
// Trash as one change, Undo brings both back; on a phone a long press selects. (Runs after the other tests that
// change the library.)
import { join } from "node:path";
import { devices, expect, type Page, test } from "@playwright/test";

const shot = (name: string) => join(process.env.E2E_SHOTS ?? "test-results", `${name}.png`);

async function total(page: Page): Promise<number> {
  const r = await page.request.get("/api/timeline");
  return ((await r.json()).months as { count: number }[]).reduce((n, m) => n + m.count, 0);
}

test("Ctrl-click two, Delete them as one change; Undo brings both back", async ({ page }) => {
  await page.goto("/");
  const tiles = page.locator(".hp-tile[data-id]");
  await expect(tiles.nth(1)).toBeVisible();
  const before = await total(page);
  await tiles.nth(0).click({ modifiers: ["ControlOrMeta"] });
  await tiles.nth(1).click({ modifiers: ["ControlOrMeta"] });
  const bar = page.getByRole("toolbar", { name: "Selection" });
  await expect(bar.getByText("2 selected")).toBeVisible();
  await expect(page.locator(".hp-tile.is-picked")).toHaveCount(2);
  await expect(bar.getByRole("button", { name: "Rotate" })).toHaveCount(0); // (only in the viewer)
  await page.screenshot({ path: shot("selected") });
  await bar.getByRole("button", { name: "Delete" }).click();
  await expect(bar).toHaveCount(0);
  await expect.poll(() => total(page)).toBe(before - 2);
  await page.getByRole("toolbar", { name: "HomePix" }).getByRole("button", { name: "Menu" }).click();
  await expect(page.getByText("Deleted 2 photos")).toBeVisible();
  await page.getByRole("menuitem", { name: "Undo" }).click();
  await expect.poll(() => total(page)).toBe(before);
});

test("Escape clears the selection", async ({ page }) => {
  await page.goto("/");
  await page
    .locator(".hp-tile[data-id]")
    .first()
    .click({ modifiers: ["ControlOrMeta"] });
  await expect(page.getByText("1 selected")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("toolbar", { name: "HomePix" })).toBeVisible();
});

test.describe("on a phone", () => {
  const { defaultBrowserType: _, ...pixel } = devices["Pixel 7"];
  test.use(pixel);
  test("a long press selects, and the bar shows", async ({ page }) => {
    await page.goto("/");
    const tile = page.locator(".hp-tile[data-id]").first();
    await expect(tile).toBeVisible();
    await tile.dispatchEvent("pointerdown", { pointerType: "touch", pointerId: 1, isPrimary: true });
    await page.waitForTimeout(700);
    await tile.dispatchEvent("pointerup", { pointerType: "touch", pointerId: 1, isPrimary: true });
    await expect(page.getByText("1 selected")).toBeVisible();
    await page.screenshot({ path: shot("selected-phone") });
    await page.getByRole("button", { name: "Clear selection" }).tap();
    await expect(page.getByRole("toolbar", { name: "HomePix" })).toBeVisible();
  });
});
