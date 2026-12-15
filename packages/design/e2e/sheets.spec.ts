// SPDX-License-Identifier: Apache-2.0
// The page's bar, its cards and the menu are see-through and blur what is behind them (sheet.opacity), so the aluminium shows faintly, by day and
// by night; a bar elsewhere (over a photo) stays solid.
import { expect, test } from "@playwright/test";

for (const theme of ["day", "night"] as const) {
  test(`the page's bar, cards and menu are see-through by ${theme}`, async ({ page }) => {
    await page.goto("/");
    const backgrounds = await page.evaluate((t) => {
      document.documentElement.setAttribute("data-theme", t);
      document.body.innerHTML =
        '<main class="ds-page"><nav class="ds-bar"></nav><section class="ds-card"></section></main><nav class="ds-bar lone"></nav><div class="ds-menu__popover"></div>';
      return [".ds-page > .ds-bar", ".ds-card", ".lone", ".ds-menu__popover"].map(
        (s) => getComputedStyle(document.querySelector(s)!).backgroundColor,
      );
    }, theme);
    const alpha = (c: string) => Number(/[\d.]+(?=\)$)/.exec(c)?.[0]);
    expect(alpha(backgrounds[0]!)).toBeCloseTo(0.4, 2);
    expect(alpha(backgrounds[1]!)).toBeCloseTo(0.4, 2);
    expect(alpha(backgrounds[3]!)).toBeCloseTo(0.4, 2);
    expect(backgrounds[2]).toMatch(/^rgb\(/);
    const blurs = await page.evaluate(() =>
      [".ds-page > .ds-bar", ".ds-card", ".ds-menu__popover", ".lone"].map(
        (s) => getComputedStyle(document.querySelector(s)!).backdropFilter,
      ),
    );
    expect(blurs).toEqual(["blur(12px)", "blur(12px)", "blur(12px)", "none"]);
  });
}
