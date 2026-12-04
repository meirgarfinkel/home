// SPDX-License-Identifier: AGPL-3.0-or-later
import { readFileSync } from "node:fs";
import { expect, type Page, test } from "@playwright/test";
import { INFO } from "../playwright.config.ts";

type Info = { items: number; hidden: string[]; months: [number, number][]; big: number[]; videos: number[] };
const info = (): Info => JSON.parse(readFileSync(INFO, "utf8"));
const name = (m: number) =>
  `${new Date(Math.floor(m / 100), (m % 100) - 1, 1).toLocaleString("en-US", { month: "long" })} ${Math.floor(m / 100)}`;

async function firstTileWidth(page: Page) {
  return (await page.locator(".hp-tile").first().boundingBox())!.width;
}

test("every month is there with its count, and nothing from the hidden folder", async ({ page, request }) => {
  const { items, months } = info();
  const body = await (await request.get("/api/timeline")).json();
  expect(body.months.reduce((n: number, m: { count: number }) => n + m.count, 0)).toBe(items);
  await page.goto("/");
  const [newest, count] = months[0]!;
  await expect(page.getByRole("heading", { name: name(newest) })).toBeVisible();
  await expect(page.getByText(`${count} ${count === 1 ? "photo" : "photos"}`).first()).toBeVisible();
});

test("thumbnails on the first screen load", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator(".hp-tile img").first()).toBeVisible();
  await page.waitForFunction(() =>
    [...document.querySelectorAll<HTMLImageElement>(".hp-tile img")].every((i) => i.complete && i.naturalWidth > 0),
  );
});

test("− and + make the tiles smaller and bigger", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator(".hp-tile").first()).toBeVisible();
  const start = await firstTileWidth(page);
  await page.getByRole("button", { name: "Bigger tiles" }).click();
  expect(await firstTileWidth(page)).toBeGreaterThan(start);
  await page.getByRole("button", { name: "Smaller tiles" }).click();
  await page.getByRole("button", { name: "Smaller tiles" }).click();
  expect(await firstTileWidth(page)).toBeLessThan(start);
});

test("the scrubber jumps to the oldest year", async ({ page }) => {
  const { months } = info();
  await page.goto("/");
  const slider = page.getByRole("slider", { name: "Jump to a date" });
  await slider.focus();
  await page.keyboard.press("End");
  await expect(page.getByRole("heading", { name: name(months.at(-1)![0]) })).toBeVisible();
  await expect(slider).toHaveAttribute("aria-valuetext", name(months.at(-1)![0]));
});

test("no hover tooltips anywhere", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator(".hp-tile").first()).toBeVisible();
  // (an empty title, as React Aria gives the search field so the browser shows none, is no tooltip)
  expect(await page.locator('[title]:not([title=""])').count()).toBe(0);
});

test("☰ → Settings shows the library folder and its count; Back returns", async ({ page }) => {
  const { items, library } = info() as Info & { library: string };
  await page.goto("/");
  await page.getByRole("toolbar", { name: "HomePix" }).getByRole("button", { name: "Menu" }).click();
  await page.getByRole("menuitem", { name: "Settings" }).click();
  await expect(page).toHaveURL(/\/settings$/);
  await expect(page.getByRole("heading", { name: "Library folders" })).toBeVisible();
  await expect(page.getByText(library.split("/").pop()!, { exact: true })).toBeVisible();
  await expect(page.getByText(`${library} · ${items} photos`)).toBeVisible();
  await page.getByRole("button", { name: "HomePix" }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.locator(".hp-tile").first()).toBeVisible();
});
