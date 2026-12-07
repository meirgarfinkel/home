// SPDX-License-Identifier: AGPL-3.0-or-later
// Declutter in a real browser, on the small synthetic library (serve_for_e2e.py makes two photos plainly
// screenshots). Keep, then Undo; Move to Trash, then Undo: the library ends as it began. (Runs after Move all's
// test: both use Undo, which takes back the last change.)
import { readFileSync } from "node:fs";
import { expect, type Page, test } from "@playwright/test";
import { INFO } from "../playwright.config.ts";

const SLOWER = process.env.CI ? 2 : 1; // (CI runners are slower: speed targets doubled there, as speed.spec.ts)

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
  const one = (await page.getByRole("button", { name: "Screenshots, photo 1", exact: true }).boundingBox())!;
  const three = (await page.getByRole("button", { name: "Screenshots, photo 3", exact: true }).boundingBox())!;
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

test("16,000 listed: a tap answers at once and scrolling stays smooth", async ({ page }) => {
  // (the page's own answer made big: the library's thumbnails over and over, under made-up ids)
  const real = await (await page.request.get("/api/declutter")).json();
  const fps: string[] = real.sections.flatMap((s: { fingerprints: string[] }) => s.fingerprints);
  const ids = Array.from({ length: 16_000 }, (_, i) => 1_000_000 + i);
  const big = {
    sections: [0, 1, 2, 3].map((k) => ({
      key: ["ads", "screenshots", "documents", "memes"][k],
      title: ["Ads and flyers", "Screenshots", "Documents and receipts", "Memes and forwarded images"][k],
      ids: ids.slice(k * 4000, (k + 1) * 4000),
      fingerprints: ids.slice(k * 4000, (k + 1) * 4000).map((_, i) => fps[i % fps.length]),
    })),
    total: 16_000,
    unread: 0,
    problem: null,
  };
  await page.route("**/api/declutter", (route) => route.fulfill({ json: big }));
  await page.goto("/declutter");
  const first = page.getByRole("button", { name: "Screenshots, photo 1", exact: true });
  await expect(page.getByRole("button", { name: "Ads and flyers, photo 1", exact: true })).toBeVisible();
  expect(await page.locator("[data-tick-id]").count()).toBeLessThan(400); // (only what's near the screen)

  // a tap: from the press to the button showing, in the page's own time
  const tap = await page.evaluate(async () => {
    const tile = document.querySelector<HTMLElement>("[data-tick-id]")!;
    const start = performance.now();
    tile.click();
    while (![...document.querySelectorAll("button")].some((b) => b.textContent === "Keep 1"))
      await new Promise(requestAnimationFrame);
    return performance.now() - start;
  });
  console.log(`tap → Keep 1: ${tap.toFixed(0)} ms`);
  expect(tap).toBeLessThan(100 * SLOWER);

  // scrolling: the slowest frames while scrolling a long way
  const frames = await page.evaluate(async () => {
    const area = document.querySelector<HTMLElement>(".hp-clutter-scroll")!;
    const times: number[] = [];
    let last = performance.now();
    for (let i = 0; i < 120; i++) {
      area.scrollTop += 300;
      await new Promise(requestAnimationFrame);
      const t = performance.now();
      times.push(t - last);
      last = t;
    }
    return times.sort((a, b) => a - b);
  });
  const p95 = frames[Math.floor(frames.length * 0.95)]!;
  console.log(`scroll frames: median ${frames[60]!.toFixed(1)} ms, 95th ${p95.toFixed(1)} ms`);
  expect(p95).toBeLessThan(50 * SLOWER);
  await expect(first).toBeAttached({ attached: false });
});
