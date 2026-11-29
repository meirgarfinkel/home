// SPDX-License-Identifier: AGPL-3.0-or-later
// The viewer in a real browser, on the small synthetic library (with six camera-sized photos).
import { readFileSync } from "node:fs";
import { devices, expect, type Page, test } from "@playwright/test";
import { INFO } from "../playwright.config.ts";

type Info = { big: number[]; videos: number[] };
const info = (): Info => JSON.parse(readFileSync(INFO, "utf8"));
const SLOWER = process.env.CI ? 2 : 1;

/** The viewer's photo is on screen (its screen image loaded). */
const photoShown = (wanted: number) => {
  const img = document.querySelector<HTMLImageElement>(`.hp-stage img[src^="/media/${wanted}/screen/"]`);
  return !!img && img.complete && img.naturalWidth > 0;
};

async function openTile(page: Page, id: number) {
  await page.goto("/");
  const tile = page.locator(`.hp-tile[data-id="${id}"]`);
  await tile.scrollIntoViewIfNeeded();
  await tile.click();
}

test("a tile opens its photo, the arrows move, Escape returns to the same place", async ({ page }) => {
  const first = info().big[0]!;
  await page.goto("/");
  const grid = page.locator(".hp-grid");
  await page.locator(`.hp-tile[data-id="${first}"]`).scrollIntoViewIfNeeded();
  const scrolled = await grid.evaluate((g) => g.scrollTop);
  await page.locator(`.hp-tile[data-id="${first}"]`).click();
  await expect(page).toHaveURL(new RegExp(`/photo/${first}$`));
  await page.waitForFunction(photoShown, first);
  await page.keyboard.press("ArrowRight");
  await expect(page).not.toHaveURL(new RegExp(`/photo/${first}$`));
  await page.keyboard.press("ArrowLeft");
  await expect(page).toHaveURL(new RegExp(`/photo/${first}$`));
  await page.keyboard.press("Escape");
  await expect(page).toHaveURL(/\/$/);
  expect(await grid.evaluate((g) => g.scrollTop)).toBe(scrolled);
});

test("Home and End go to the library's first and last item, across months", async ({ page }) => {
  const first = info().big[0]!;
  await openTile(page, first);
  await page.waitForFunction(photoShown, first);
  await page.keyboard.press("End");
  await expect(page).not.toHaveURL(new RegExp(`/photo/${first}$`));
  const last = page.url();
  await page.keyboard.press("Home");
  await expect(page).toHaveURL(new RegExp(`/photo/${first}$`));
  await page.keyboard.press("End");
  await expect(page).toHaveURL(last);
});

test("the wheel zooms and never changes photo; 0 fits again", async ({ page }) => {
  const id = info().big[0]!;
  await openTile(page, id);
  await page.waitForFunction(photoShown, id);
  const layer = page.locator(".hp-stage__layer");
  const scale = async () => Number(/scale\(([\d.]+)\)/.exec((await layer.getAttribute("style")) ?? "")?.[1]);
  const fitted = await scale();
  await page.mouse.move(640, 360);
  await page.mouse.wheel(0, -300);
  await expect.poll(scale).toBeGreaterThan(fitted * 1.5);
  await expect(page).toHaveURL(new RegExp(`/photo/${id}$`));
  await page.keyboard.press("0");
  await expect.poll(scale).toBeCloseTo(fitted);
});

test("I opens the info beside the photo, with the bar still there", async ({ page }) => {
  const id = info().big[0]!;
  await openTile(page, id);
  await page.waitForFunction(photoShown, id);
  await page.keyboard.press("i");
  const panel = page.getByRole("complementary", { name: "Info" });
  await expect(panel).toBeVisible();
  await expect(panel.getByText("written in the photo (EXIF)")).toBeVisible();
  await expect(page.getByRole("toolbar", { name: "Photo" })).toBeVisible();
});

test("a video the browser can't play says so", async ({ page }) => {
  await page.goto(`/photo/${info().videos[0]}`);
  await expect(page.getByText("This video can't play in this browser.")).toBeVisible({ timeout: 10_000 });
});

test("opening a camera-sized photo and moving to the next is quick", async ({ page }) => {
  const a = info().big[0]!;
  await page.goto("/");
  await page.locator(`.hp-tile[data-id="${a}"]`).scrollIntoViewIfNeeded();
  let start = Date.now();
  await page.locator(`.hp-tile[data-id="${a}"]`).click();
  await page.waitForFunction(photoShown, a, { polling: "raf" });
  const open = Date.now() - start;
  await page.waitForTimeout(500); // the neighbours load ahead
  start = Date.now();
  await page.keyboard.press("ArrowRight");
  await expect(page).not.toHaveURL(new RegExp(`/photo/${a}$`));
  const b = Number(/\/photo\/(\d+)/.exec(page.url())![1]);
  await page.waitForFunction(photoShown, b, { polling: "raf" });
  const move = Date.now() - start;
  console.log(`open a photo: ${open} ms (target ${300 * SLOWER}); next: ${move} ms (target ${100 * SLOWER})`);
  expect(open).toBeLessThanOrEqual(300 * SLOWER);
  expect(move).toBeLessThanOrEqual(100 * SLOWER);
});

test.describe("on a phone", () => {
  const { defaultBrowserType: _, ...pixel } = devices["Pixel 7"];
  test.use(pixel);
  test("only a back arrow; a swipe up brings the info", async ({ page }) => {
    const id = info().big[0]!;
    await openTile(page, id);
    await page.waitForFunction(photoShown, id);
    const dialog = page.getByRole("dialog", { name: "Photo" });
    const buttons = await dialog.getByRole("button").evaluateAll((bs) => bs.map((b) => b.getAttribute("aria-label")));
    expect(buttons).toEqual(["Back"]);
    const box = (await page.locator(".hp-stage").boundingBox())!;
    const x = box.x + box.width / 2;
    await page.mouse.move(x, box.y + box.height * 0.7);
    await page.mouse.down();
    await page.mouse.move(x, box.y + box.height * 0.3, { steps: 6 });
    await page.mouse.up();
    await expect(page.getByRole("complementary", { name: "Info" })).toBeVisible();
  });
});
