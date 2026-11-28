// SPDX-License-Identifier: Apache-2.0
// The switch and slider carry no white light (no glare on the thumb; by day no white lip on the track), a switch
// thumb stays flat when pressed (it only slides), and the paper grain is drawn at twice the pixel density.
import { expect, type Page, test } from "@playwright/test";

const style = (page: Page, selector: string, prop: string) =>
  page
    .locator(selector)
    .first()
    .evaluate((el, p) => getComputedStyle(el).getPropertyValue(p), prop);

const WHITE = /rgba?\(255, 255, 255/;

async function open(page: Page, theme: "day" | "night") {
  await page.goto("/");
  await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
}

for (const theme of ["day", "night"] as const) {
  test(`switch and slider have no white light by ${theme}`, async ({ page }) => {
    await open(page, theme);
    // Thumbs never carry white light. Tracks don't by day; by night they catch light on their lower edge
    // like every sunk part (sunk-controls.spec.ts), which the owner chose later.
    const sels =
      theme === "day"
        ? [".ds-switch__thumb", ".ds-slider__thumb", ".ds-switch__track"]
        : [".ds-switch__thumb", ".ds-slider__thumb"];
    for (const sel of sels) {
      expect(await style(page, sel, "box-shadow"), sel).not.toMatch(WHITE);
    }
    for (const sel of [".ds-switch__thumb", ".ds-slider__thumb"]) {
      expect(await style(page, sel, "background-image"), sel).toBe("none");
    }
    const trackShadow = await page
      .locator(".ds-slider__track")
      .first()
      .evaluate((el) => getComputedStyle(el, "::before").boxShadow);
    if (theme === "day") expect(trackShadow).not.toMatch(WHITE);
  });

  test(`a pressed switch thumb looks the same as at rest by ${theme}`, async ({ page }) => {
    await open(page, theme);
    const rest = await style(page, ".ds-switch:not(.is-pressed):not(.is-hovered) .ds-switch__thumb", "box-shadow");
    expect(await style(page, ".ds-switch.is-pressed .ds-switch__thumb", "box-shadow")).toBe(rest);
  });
}

test("page and control grain are drawn at twice the pixel density", async ({ page }) => {
  await open(page, "day");
  expect(await page.evaluate(() => getComputedStyle(document.body, "::before").backgroundSize)).toBe("128px auto");
  expect(await style(page, ".ds-button", "--ds-texture-control-tile")).toBe("64px");
});
