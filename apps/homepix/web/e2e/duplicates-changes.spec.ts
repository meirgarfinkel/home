// SPDX-License-Identifier: AGPL-3.0-or-later
// Duplicates in a real browser, on the small synthetic library (serve_for_e2e.py plants two groups: a photo copied
// into Copies/, and one with a smaller copy in Small/ that has a location it lacks). Move all, then Undo: the
// library ends as it began. (Runs after the faces test: both use Undo, which takes back the last change.)
import { readFileSync } from "node:fs";
import { expect, type Page, test } from "@playwright/test";
import { INFO } from "../playwright.config.ts";

type Info = { dups: { exact: number[]; near: number[]; small: string; copy: string } };
const info = (): Info => JSON.parse(readFileSync(INFO, "utf8"));
const total = async (page: Page) => {
  const body = await (await page.request.get("/api/timeline")).json();
  return body.months.reduce((n: number, m: { count: number }) => n + m.count, 0) as number;
};

test("Duplicates: the marked copy is kept, Move all takes the extras and a detail, Undo brings them back", async ({
  page,
}) => {
  const { dups } = info();
  const before = await total(page);
  await page.goto("/");
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("menuitem", { name: "Duplicates" }).click();
  await expect(page).toHaveURL(/\/duplicates$/);
  await expect(page.getByText("2 groups, 2 extra copies")).toBeVisible();
  await expect(page.getByText("The marked copy is kept. Tap another to keep it instead.")).toBeVisible();

  // a tap keeps another copy (and a tap on the first keeps it again)
  const copy = page.getByRole("button", { name: new RegExp(dups.copy.replace(/[.]/g, "\\.")) });
  await expect(copy).toHaveAttribute("aria-pressed", "false");
  await copy.click();
  await expect(copy).toHaveAttribute("aria-pressed", "true");
  const group = page.getByRole("group").filter({ has: copy });
  await group.locator(".hp-dups-copy[aria-pressed=false]").click();
  await expect(copy).toHaveAttribute("aria-pressed", "false");

  // a double click opens a copy in the viewer; Back comes back to the page
  await copy.dblclick();
  await expect(page).toHaveURL(new RegExp(`/photo/${dups.exact[1]}$`));
  await expect(page.getByRole("dialog", { name: "Photo" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page).toHaveURL(/\/duplicates$/);

  await page.getByRole("button", { name: "Move all 2 extras to Trash…" }).click();
  const dialog = page.getByRole("dialog", { name: "Move duplicates to the Trash" });
  await expect(dialog.getByText("2 files will move to the Trash, from 2 groups of duplicates.")).toBeVisible();
  await expect(dialog.getByText(`Location from ${dups.small}`, { exact: false })).toBeVisible();
  await dialog.getByRole("button", { name: "Move 2 files to Trash" }).click();
  await expect(page.getByText("No duplicates.")).toBeVisible();
  expect(await total(page)).toBe(before - 2);

  await page.getByRole("button", { name: "Menu" }).click();
  await expect(page.getByRole("menuitem", { name: "Undo" })).toHaveAccessibleDescription(
    "Moved 2 duplicates to the Trash",
  );
  await page.getByRole("menuitem", { name: "Undo" }).click();
  await expect(page.getByText("2 groups, 2 extra copies")).toBeVisible();
  expect(await total(page)).toBe(before);
});

test("on a phone the copies wrap and the bar at the bottom is in reach", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/duplicates");
  const button = page.getByRole("button", { name: /^Move all/ });
  await expect(button).toBeVisible();
  const box = (await button.boundingBox())!;
  expect(box.y + box.height).toBeLessThanOrEqual(844);
  expect(box.y).toBeGreaterThan(600);
  const copies = page.locator(".hp-dups-copy");
  await expect(copies.first()).toBeVisible();
  for (const c of await copies.all())
    expect((await c.boundingBox())!.x + (await c.boundingBox())!.width).toBeLessThanOrEqual(390);
  await page.screenshot({ path: "test-results/duplicates-phone.png" });
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.screenshot({ path: "test-results/duplicates-computer.png" });
  // on a computer, its own size at the bar's right end
  const wide = (await button.boundingBox())!;
  const bar = (await page.locator(".hp-dock").boundingBox())!;
  expect(wide.width).toBeLessThan(640);
  expect(Math.abs(bar.x + bar.width - (wide.x + wide.width))).toBeLessThan(40);
});
