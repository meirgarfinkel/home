// SPDX-License-Identifier: AGPL-3.0-or-later
// Delete in the viewer sends the photo to the Trash (the test server's own); Undo in the menu brings it back.
// (Runs after the other browser tests: it changes the library they count.)
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "@playwright/test";
import { INFO } from "../playwright.config.ts";

type Info = { big: number[]; library: string; trash: string; months: [number, number][] };
const info = (): Info => JSON.parse(readFileSync(INFO, "utf8"));
const trashed = () => (existsSync(info().trash) ? readdirSync(info().trash) : []);

test("Delete sends the photo to the Trash and moves on; Undo in the menu brings it back", async ({ page }) => {
  const first = info().big[0]!;
  const m = String(info().months[0]![0]);
  const order: number[] = (await (await page.request.get(`/api/timeline/${m.slice(0, 4)}-${m.slice(4)}`)).json()).ids;
  const next = order[order.indexOf(first) + 1]!;
  const file = join(info().library, "Big", "BIG_0.jpg");
  expect(existsSync(file)).toBe(true);
  await page.goto("/");
  await page.locator(`.hp-tile[data-id="${first}"]`).click();
  await expect(page).toHaveURL(new RegExp(`/photo/${first}$`));

  await page.getByRole("toolbar", { name: "Photo" }).getByRole("button", { name: "Menu" }).click();
  await page.getByRole("menuitem", { name: "Delete" }).click();
  await expect(page).toHaveURL(new RegExp(`/photo/${next}$`)); // the next photo, in the timeline's order
  expect(existsSync(file)).toBe(false);
  expect(trashed()).toContain("BIG_0.jpg");

  await expect(page.getByRole("menu")).toHaveCount(0); // (the photo menu has closed: Escape is the viewer's)
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog", { name: "Photo" })).toHaveCount(0);
  await expect(page.locator(`.hp-tile[data-id="${first}"]`)).toHaveCount(0); // gone from the timeline
  await page.getByRole("toolbar", { name: "HomePix" }).getByRole("button", { name: "Menu" }).click();
  await expect(page.getByRole("menuitem", { name: "Undo" })).toHaveAccessibleDescription("Deleted BIG_0.jpg");
  await page.getByRole("menuitem", { name: "Undo" }).click();

  await expect.poll(() => existsSync(file)).toBe(true);
  expect(trashed()).not.toContain("BIG_0.jpg");
  await expect(page.locator(`.hp-tile[data-id="${first}"]`)).toHaveCount(1); // back in the timeline
});
