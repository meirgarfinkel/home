// SPDX-License-Identifier: Apache-2.0
import { expect, type Page, test } from "@playwright/test";

const SECTIONS = [
  "button",
  "pebble",
  "segmented-control",
  "switch",
  "checkbox",
  "slider",
  "text-field",
  "search-field",
  "progress-line",
  "bar",
  "menu",
  "dialog",
  "setup",
  "layers",
];

async function open(page: Page, theme?: "day" | "night") {
  await page.goto("/");
  if (theme) await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
  await page.evaluate(() => document.fonts.ready);
}

for (const theme of ["day", "night"] as const) {
  for (const id of SECTIONS) {
    test(`${id} looks right by ${theme}`, async ({ page }) => {
      await open(page, theme);
      await expect(page.getByTestId(`section-${id}`)).toHaveScreenshot(`${id}-${theme}.png`);
    });
  }
}

test.describe("with the system set to dark and no choice made", () => {
  test.use({ colorScheme: "dark" });
  for (const id of SECTIONS) {
    test(`${id} looks the same as night`, async ({ page }) => {
      await open(page);
      await expect(page.getByTestId(`section-${id}`)).toHaveScreenshot(`${id}-night.png`);
    });
  }
});

test.describe("on a 320 px screen", () => {
  test.use({ viewport: { width: 320, height: 800 } });
  test("nothing overflows sideways", async ({ page }) => {
    await open(page, "day");
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
    await expect(page).toHaveScreenshot("narrow-day.png", { fullPage: true });
  });
});

test("pressing a button never moves its label", async ({ page }) => {
  await open(page, "day");
  const button = page.getByTestId("section-button").getByRole("button", { name: "Cancel" }).first();
  const label = button.locator(".ds-button__label");
  const rest = await label.boundingBox();
  await button.hover();
  await page.mouse.down();
  expect(await button.getAttribute("data-pressed")).toBe("true");
  expect(await label.boundingBox()).toEqual(rest);
  expect(await button.evaluate((el) => getComputedStyle(el).transform)).toBe("none");
  await page.mouse.up();
});

test("a mouse click shows no focus ring; Tab does", async ({ page }) => {
  await open(page, "day");
  const button = page.getByTestId("section-button").getByRole("button", { name: "Cancel" }).first();
  await button.click();
  expect(await button.evaluate((el) => getComputedStyle(el).outlineStyle)).toBe("none");
  await page.keyboard.press("Tab");
  expect(await page.evaluate(() => getComputedStyle(document.activeElement!).outlineStyle)).toBe("solid");
});

test.describe("with reduced motion", () => {
  test.use({ reducedMotion: "reduce" });
  test("a pressed pebble doesn't squish and nothing animates", async ({ page }) => {
    await open(page, "day");
    const pebble = page.getByTestId("section-pebble").getByRole("button", { name: "Back" }).first();
    await pebble.hover();
    await page.mouse.down();
    const style = await pebble.evaluate((el) => {
      const s = getComputedStyle(el);
      return { transform: s.transform, duration: s.transitionDuration };
    });
    expect(["none", "matrix(1, 0, 0, 1, 0, 0)"]).toContain(style.transform);
    expect(style.duration.split(",").every((d) => d.trim() === "0s")).toBe(true);
    await page.mouse.up();
  });
});
