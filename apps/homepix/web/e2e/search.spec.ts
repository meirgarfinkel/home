// SPDX-License-Identifier: AGPL-3.0-or-later
// Search in a real browser, on the small synthetic library with search seeded (serve_for_e2e.py): Ann Lee in
// three photos, two photos of a "boat" (one of them with Ann), every other photo read as nothing in particular.
import { readFileSync } from "node:fs";
import { devices, expect, type Page, test } from "@playwright/test";
import { INFO } from "../playwright.config.ts";

type Info = {
  search: { person: string; ann: number[]; boats: number[]; ann_boat: number; day: string; on_day: number[] };
};
const info = (): Info["search"] => (JSON.parse(readFileSync(INFO, "utf8")) as Info).search;

const tileIds = (page: Page) =>
  page.locator(".hp-tile[data-id]").evaluateAll((els) => els.map((e) => Number(e.getAttribute("data-id"))));

async function searchFor(page: Page, text: string) {
  await page.goto("/");
  const field = page.getByRole("searchbox", { name: "Search" });
  await field.fill(text);
  await field.press("Enter");
}

test("a person and a description find just their photo", async ({ page }) => {
  await searchFor(page, "ann lee on a boat");
  await expect(page.getByText('Ann Lee · "boat" · 1 photo')).toBeVisible();
  await expect.poll(() => tileIds(page)).toEqual([info().ann_boat]);
});

test("a person alone finds all their photos", async ({ page }) => {
  await searchFor(page, "ann lee");
  await expect.poll(async () => (await tileIds(page)).sort()).toEqual([...info().ann].sort());
});

test("a date alone finds that day's photos", async ({ page }) => {
  await searchFor(page, info().day);
  await expect.poll(async () => (await tileIds(page)).sort()).toEqual([...info().on_day].sort());
});

test("the viewer walks the results, and Back returns to them with the search kept", async ({ page }) => {
  await searchFor(page, "boat");
  // the two clear matches first, then "Possibly related" (the best of the rest)
  await expect.poll(async () => (await tileIds(page)).slice(0, 2).sort()).toEqual([...info().boats].sort());
  await expect(page.getByRole("heading", { name: "Possibly related" })).toBeVisible();
  const [first, second] = await tileIds(page);
  await page.locator(`.hp-tile[data-id="${first}"]`).click();
  await expect(page).toHaveURL(new RegExp(`/photo/${first}$`));
  await page.keyboard.press("ArrowRight");
  await expect(page).toHaveURL(new RegExp(`/photo/${second}$`));
  await page.keyboard.press("Escape");
  await expect(page).toHaveURL(/\/search\?q=boat$/);
  await expect(page.getByRole("searchbox", { name: "Search" })).toHaveValue("boat");
  await page.reload();
  await expect.poll(async () => (await tileIds(page)).slice(0, 2).sort()).toEqual([...info().boats].sort());
});

test.describe("on a phone", () => {
  const { defaultBrowserType: _, ...pixel } = devices["Pixel 7"];
  test.use(pixel);
  test("the search icon opens the field", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "Search" }).click();
    const field = page.getByRole("searchbox", { name: "Search" });
    await field.fill("ann lee");
    await field.press("Enter");
    await expect.poll(async () => (await tileIds(page)).sort()).toEqual([...info().ann].sort());
  });
  test("the opened field takes the place of − and +, and gives it back when closed", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("button", { name: "Smaller tiles" })).toBeVisible();
    await page.getByRole("button", { name: "Search" }).click();
    await expect(page.getByRole("searchbox")).toBeVisible();
    await expect(page.getByRole("button", { name: "Smaller tiles" })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Bigger tiles" })).toHaveCount(0);
    await page.getByRole("searchbox").blur(); // left empty
    await expect(page.getByRole("button", { name: "Smaller tiles" })).toBeVisible();
    await page.getByRole("button", { name: "Search" }).click();
    await page.getByRole("searchbox").fill("boat");
    await page.getByRole("button", { name: "Clear search" }).click();
    await expect(page.getByRole("button", { name: "Smaller tiles" })).toBeVisible();
  });
  test("the bar stays one line with the field open", async ({ page }) => {
    await page.goto("/search?q=boat");
    const tops = await Promise.all(
      [
        page.getByRole("button", { name: "HomePix" }),
        page.getByRole("searchbox"),
        page.getByRole("button", { name: "Menu" }),
      ].map(async (el) => (await el.boundingBox())?.y ?? -1),
    );
    expect(Math.max(...tops) - Math.min(...tops)).toBeLessThan(10);
  });
});
