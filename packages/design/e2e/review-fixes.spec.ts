// SPDX-License-Identifier: Apache-2.0
// Checks from the final review: raised surfaces cast shadows, presses show everywhere, tracks are pills,
// touch targets are big enough.
import { expect, type Page, test } from "@playwright/test";

async function open(page: Page) {
  await page.goto("/");
  await page.evaluate(() => document.documentElement.setAttribute("data-theme", "day"));
}

const style = (page: Page, selector: string, prop: string) =>
  page
    .locator(selector)
    .first()
    .evaluate((el, p) => getComputedStyle(el).getPropertyValue(p), prop);

test("raised surfaces cast shadows", async ({ page }) => {
  await open(page);
  for (const sel of [
    ".ds-pebble",
    ".ds-bar",
    ".ds-menu__popover",
    ".ds-dialog__surface",
    ".ds-switch__thumb",
    ".ds-slider__thumb",
  ]) {
    expect(await style(page, sel, "box-shadow"), sel).not.toBe("none");
  }
});

test("a pressed button sinks in with an inner shadow", async ({ page }) => {
  await open(page);
  expect(await style(page, ".ds-button.is-pressed", "box-shadow")).toContain("inset");
});

test("a pressed slider thumb squishes", async ({ page }) => {
  await open(page);
  expect(await style(page, ".ds-slider.is-pressed .ds-slider__thumb", "scale")).toBe("0.95");
});

test("a pressed segment shows it is pressed", async ({ page }) => {
  await open(page);
  expect(await style(page, ".ds-segmented__option.is-pressed", "box-shadow")).toContain("inset");
});

test("tracks have pill ends", async ({ page }) => {
  await open(page);
  for (const sel of [".ds-switch__track", ".ds-progress__track", ".ds-slider__fill"]) {
    expect(await style(page, sel, "border-top-left-radius"), sel).toBe("999px");
  }
});

test.describe("on a touch screen", () => {
  test.use({ hasTouch: true, isMobile: true, viewport: { width: 390, height: 844 } });
  test("small controls still have 40 px targets", async ({ page }) => {
    await open(page);
    for (const sel of [".ds-search__clear", ".ds-segmented__option"]) {
      const box = await page.locator(sel).first().boundingBox();
      expect(box!.height, sel).toBeGreaterThanOrEqual(40);
    }
  });
});
