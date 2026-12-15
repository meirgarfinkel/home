// SPDX-License-Identifier: Apache-2.0
// The page's bar, its cards and the menu are see-through (sheet.opacity) and blur what is behind them (sheet.blur),
// by day and by night; a bar elsewhere (over a photo) stays solid. The values come from the tokens, so tuning them
// needs no change here.
import { expect, test } from "@playwright/test";
import { base } from "../dist/tokens.js";

const opacity = Number.parseFloat(base["sheet.opacity"]!) / 100;
const blur = `blur(${base["sheet.blur"]})`;

for (const theme of ["day", "night"] as const) {
  test(`the page's bar, cards and menu are see-through by ${theme}`, async ({ page }) => {
    await page.goto("/");
    const found = await page.evaluate((t) => {
      document.documentElement.setAttribute("data-theme", t);
      document.body.innerHTML =
        '<main class="ds-page"><nav class="ds-bar"></nav><section class="ds-card"></section></main><nav class="ds-bar lone"></nav><div class="ds-menu__popover"></div>';
      return [".ds-page > .ds-bar", ".ds-card", ".ds-menu__popover", ".lone"].map((s) => {
        const style = getComputedStyle(document.querySelector(s)!);
        return { background: style.backgroundColor, blur: style.backdropFilter };
      });
    }, theme);
    const alpha = (c: string) => Number(/[\d.]+(?=\)$)/.exec(c)?.[0]);
    for (const sheet of found.slice(0, 3)) {
      expect(alpha(sheet.background)).toBeCloseTo(opacity, 2);
      expect(sheet.blur).toBe(blur);
    }
    expect(found[3]!.background).toMatch(/^rgb\(/);
    expect(found[3]!.blur).toBe("none");
  });
}
