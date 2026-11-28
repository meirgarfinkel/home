// SPDX-License-Identifier: Apache-2.0
// Switch tracks and checkboxes sit pressed into the page like a pressed button, always; a checkbox only
// brightens on hover. Text fields and the segmented control sit a little deeper than a plain well.
import { expect, type Page, test } from "@playwright/test";

const style = (page: Page, selector: string, prop: string) =>
  page
    .locator(selector)
    .first()
    .evaluate((el, p) => getComputedStyle(el).getPropertyValue(p), prop);

const token = (page: Page, name: string) =>
  page.evaluate((n) => {
    const probe = document.createElement("div");
    probe.style.boxShadow = `var(${n})`;
    document.body.append(probe);
    const v = getComputedStyle(probe).boxShadow;
    probe.remove();
    return v;
  }, name);

for (const theme of ["day", "night"] as const) {
  test.describe(`by ${theme}`, () => {
    test.beforeEach(async ({ page }) => {
      await page.goto("/");
      await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
    });

    test("switch tracks look like a pressed button, on or off", async ({ page }) => {
      const pressed = await token(page, "--ds-elevation-pressed");
      expect(await style(page, ".ds-switch:not([data-selected]) .ds-switch__track", "box-shadow")).toContain(pressed);
      expect(await style(page, ".ds-switch[data-selected] .ds-switch__track", "box-shadow")).toContain(pressed);
    });

    test("checkboxes are always pressed in", async ({ page }) => {
      const pressed = await token(page, "--ds-elevation-pressed");
      for (const sel of [
        ".ds-checkbox:not([data-selected]):not(.is-pressed) .ds-checkbox__box",
        ".ds-checkbox[data-selected]:not(.is-pressed) .ds-checkbox__box",
        ".ds-checkbox.is-pressed .ds-checkbox__box",
      ]) {
        expect(await style(page, sel, "box-shadow"), sel).toContain(pressed);
      }
      expect(await style(page, ".ds-checkbox.is-hovered .ds-checkbox__box", "filter")).toContain("brightness");
    });

    test("fields and the segmented control sit deeper than a plain well", async ({ page }) => {
      const deep = await token(page, "--ds-elevation-field");
      expect(deep).not.toBe("none");
      expect(deep).not.toBe(await token(page, "--ds-elevation-well"));
      expect(await style(page, ".ds-field__input", "box-shadow")).toContain(deep);
      expect(await style(page, ".ds-segmented", "box-shadow")).toContain(deep);
    });
  });
}

// By night a black shadow vanishes on the near-black paper, so sunk parts also catch the light on their lower
// edge (owner chose "strong"). By day they don't.
const SUNK = [".ds-switch__track", ".ds-checkbox__box", ".ds-field__input", ".ds-segmented", ".ds-progress__track"];
const LIT_EDGE = "rgba(255, 255, 255, 0.32) 0px -1px 0px 0px inset";

const sliderTrack = (page: Page) =>
  page
    .locator(".ds-slider__track")
    .first()
    .evaluate((el) => getComputedStyle(el, "::before").boxShadow);

for (const [theme, lit] of [
  ["night", true],
  ["day", false],
] as const) {
  test(`sunk parts ${lit ? "have" : "don't have"} a lit lower edge by ${theme}`, async ({ page }) => {
    await page.goto("/");
    await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
    for (const sel of SUNK) {
      const shadow = await style(page, sel, "box-shadow");
      if (lit) expect(shadow, sel).toContain(LIT_EDGE);
      else expect(shadow, sel).not.toMatch(/rgba\(255, 255, 255, 0\.32\)/);
    }
    if (lit) expect(await sliderTrack(page)).toContain(LIT_EDGE);
  });
}

test("a pressed button doesn't get the lit edge by night", async ({ page }) => {
  await page.goto("/");
  await page.evaluate(() => document.documentElement.setAttribute("data-theme", "night"));
  expect(await style(page, ".ds-button.is-pressed", "box-shadow")).not.toContain(LIT_EDGE);
});
