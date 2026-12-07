// SPDX-License-Identifier: AGPL-3.0-or-later
// Declutter in a real browser, on the small synthetic library (serve_for_e2e.py makes two photos plainly
// screenshots). Keep, then Undo; Move to Trash, then Undo: the library ends as it began. (Runs after Move all's
// test: both use Undo, which takes back the last change.)
import { readFileSync } from "node:fs";
import { expect, type Page, test } from "@playwright/test";
import { INFO } from "../playwright.config.ts";

type Info = { search: { clutter: number[] } };
const info = (): Info => JSON.parse(readFileSync(INFO, "utf8"));
const total = async (page: Page) => {
  const body = await (await page.request.get("/api/timeline")).json();
  return body.months.reduce((n: number, m: { count: number }) => n + m.count, 0) as number;
};
/** The tile of a photo on Declutter, by its place in its section. */
const tile = async (page: Page, id: number) => {
  const body = await (await page.request.get("/api/declutter")).json();
  const shots = body.sections.find((s: { key: string }) => s.key === "screenshots");
  const at = shots.ids.indexOf(id);
  expect(at).toBeGreaterThanOrEqual(0);
  return page.getByRole("button", { name: `Screenshots, photo ${at + 1}`, exact: true });
};
const undo = async (page: Page, what: string) => {
  await page.getByRole("button", { name: "Menu" }).click();
  await expect(page.getByRole("menuitem", { name: "Undo" })).toHaveAccessibleDescription(what);
  await page.getByRole("menuitem", { name: "Undo" }).click();
};
const listed = async (page: Page, id: number) => {
  const body = await (await page.request.get("/api/declutter")).json();
  return body.sections.some((s: { ids: number[] }) => s.ids.includes(id));
};

test("Declutter: Keep and Move to Trash, each taken back by Undo", async ({ page }) => {
  const [a, b] = info().search.clutter as [number, number];
  const before = await total(page);
  await page.goto("/");
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("menuitem", { name: "Declutter" }).click();
  await expect(page).toHaveURL(/\/declutter$/);
  await expect(page.getByText("Select photos, then keep them or move them to the Trash.")).toBeVisible();

  // a double click opens a photo in the viewer; Back comes back to the page
  await (await tile(page, a)).dblclick();
  await expect(page).toHaveURL(new RegExp(`/photo/${a}$`));
  await expect(page.getByRole("dialog", { name: "Photo" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page).toHaveURL(/\/declutter$/);

  // a mouse drag sweeps a rectangle: the photos it touches are selected; from a selected one, unselected
  const shots = page.getByRole("region", { name: "Screenshots" });
  const one = (await shots.getByRole("button").nth(0).boundingBox())!;
  const three = (await shots.getByRole("button").nth(2).boundingBox())!;
  await page.mouse.move(one.x + 20, one.y + 20);
  await page.mouse.down();
  await page.mouse.move(three.x + 20, three.y + 30, { steps: 5 });
  await expect(page.locator(".hp-sweep")).toBeVisible();
  await page.mouse.up();
  await expect(page.locator(".hp-sweep")).toHaveCount(0);
  const keep3 = page.getByRole("button", { name: "Keep 3" });
  await expect(keep3).toBeVisible();
  // Keep beside Move to Trash, both at the right
  const k = (await keep3.boundingBox())!;
  const m = (await page.getByRole("button", { name: "Move 3 to Trash" }).boundingBox())!;
  expect(k.x).toBeGreaterThan(640);
  expect(m.x - (k.x + k.width)).toBeLessThan(24);
  await page.screenshot({ path: "test-results/declutter-swept.png" });
  await page.mouse.move(one.x + 20, one.y + 20);
  await page.mouse.down();
  await page.mouse.move(three.x + 20, three.y + 30, { steps: 5 });
  await page.mouse.up();
  await expect(page.getByText("Select photos, then keep them or move them to the Trash.")).toBeVisible();

  // Keep: off the list; Undo puts it back
  await (await tile(page, a)).click();
  await page.getByRole("button", { name: "Keep 1" }).click();
  await expect.poll(() => listed(page, a)).toBe(false);
  await undo(page, "Kept 1 photo");
  await expect.poll(() => listed(page, a)).toBe(true);

  // Move to Trash: both go; Undo brings them back
  await (await tile(page, a)).click();
  await (await tile(page, b)).click();
  await page.screenshot({ path: "test-results/declutter-selected.png" });
  await page.getByRole("button", { name: "Move 2 to Trash" }).click();
  await expect.poll(() => total(page)).toBe(before - 2);
  await undo(page, "Deleted 2 photos");
  await expect.poll(() => total(page)).toBe(before);
  await expect.poll(() => listed(page, b)).toBe(true);
  await page.screenshot({ path: "test-results/declutter-computer.png" });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: "test-results/declutter-phone.png" });
});
