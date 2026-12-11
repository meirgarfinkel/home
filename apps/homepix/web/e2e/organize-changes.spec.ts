// SPDX-License-Identifier: AGPL-3.0-or-later
// Rotate in the viewer (R, and the photo menu) turns the photo; Organize library in ☰ shows what it would do,
// does it, and Undo takes it back. (Runs after the other tests that change the library.)
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { devices, expect, test } from "@playwright/test";
import { INFO } from "../playwright.config.ts";

type Info = { big: number[]; library: string };
const info = (): Info => JSON.parse(readFileSync(INFO, "utf8"));
const shot = (name: string) => join(process.env.E2E_SHOTS ?? "test-results", `${name}.png`);

test("Rotate turns the photo a quarter turn clockwise; Undo turns it back", async ({ page }) => {
  const first = info().big[0]!;
  const item = async () => (await page.request.get(`/api/item/${first}`)).json();
  const before = await item();
  test.skip(!before.canRotate, "ExifTool isn't installed here");
  const [w, h] = before.dimensions;
  await page.goto(`/photo/${first}`);
  await expect(page.locator(".hp-viewer-day")).not.toBeEmpty(); // (its info has come: R does nothing before)
  await page.keyboard.press("r");
  await expect.poll(async () => (await item()).dimensions).toEqual([h, w]);
  await page.getByRole("toolbar", { name: "Photo" }).getByRole("button", { name: "Menu" }).click();
  await page.getByRole("menuitem", { name: "Rotate" }).click();
  await expect.poll(async () => (await item()).dimensions).toEqual([w, h]); // half a turn: upside down
  const turned = (await item()).id;
  const fp = async () => {
    const r = await page.request.get(`/api/timeline`);
    const months: { month: string }[] = (await r.json()).months;
    for (const m of months) {
      const list = await (await page.request.get(`/api/timeline/${m.month}`)).json();
      const i = list.ids.indexOf(turned);
      if (i >= 0) return list.fingerprints[i] as string;
    }
    return "";
  };
  const now = await fp();
  // the viewer shows the photo's new pictures (by its new fingerprint)
  await expect(page.locator(`img[src*="/media/${turned}/screen/${now}"]`).first()).toBeAttached();
  await page.waitForTimeout(500);
  await page.screenshot({ path: shot("rotated") });
  await page.keyboard.press("Escape");
  for (let i = 0; i < 2; i++) {
    await page.getByRole("toolbar", { name: "HomePix" }).getByRole("button", { name: "Menu" }).click();
    await page.getByRole("menuitem", { name: "Undo" }).click();
    await expect(page.getByRole("menu")).toHaveCount(0);
  }
  await expect.poll(async () => (await item()).dimensions).toEqual([w, h]);
});

test("Organize library: the preview, then the files named by date in year folders; Undo puts them back", async ({
  page,
}) => {
  const file = join(info().library, "Big", "BIG_0.jpg");
  expect(existsSync(file)).toBe(true);
  await page.goto("/");
  await page.getByRole("toolbar", { name: "HomePix" }).getByRole("button", { name: "Menu" }).click();
  await page.getByRole("menuitem", { name: "Organize library" }).click();
  const dialog = page.getByRole("dialog", { name: "Organize library" });
  await expect(dialog.getByText(/moved to (its|their) year folder/)).toBeVisible();
  await page.screenshot({ path: shot("organize-preview") });
  await dialog.getByRole("button", { name: /^Organize \d/ }).click();
  await expect(dialog).toHaveCount(0);
  await expect.poll(() => existsSync(file)).toBe(false);
  await page.getByRole("toolbar", { name: "HomePix" }).getByRole("button", { name: "Menu" }).click();
  await expect(page.getByRole("menuitem", { name: "Undo" })).toHaveAccessibleDescription(/^Organized \d/);
  await page.getByRole("menuitem", { name: "Undo" }).click();
  await expect.poll(() => existsSync(file), { timeout: 20_000 }).toBe(true);
});

test.describe("on a phone", () => {
  const { defaultBrowserType: _, ...pixel } = devices["Pixel 7"];
  test.use(pixel);
  test("Rotate is a button along the bottom, and turns the photo; Undo turns it back", async ({ page }) => {
    const first = info().big[0]!;
    const item = async () => (await page.request.get(`/api/item/${first}`)).json();
    const before = await item();
    test.skip(!before.canRotate, "ExifTool isn't installed here");
    const [w, h] = before.dimensions;
    await page.goto(`/photo/${first}`);
    await page.getByRole("button", { name: "Rotate" }).tap();
    await expect.poll(async () => (await item()).dimensions).toEqual([h, w]);
    await page.screenshot({ path: shot("rotated-phone") });
    expect(
      (await page.request.post("/api/changes/undo", { headers: { Origin: new URL(page.url()).origin } })).ok(),
    ).toBe(true);
    await expect.poll(async () => (await item()).dimensions).toEqual([w, h]);
  });
});
