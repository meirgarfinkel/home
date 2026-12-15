// SPDX-License-Identifier: Apache-2.0
import { day, night } from "../dist/tokens.js";
import { contrastRatio } from "../src/contrast.ts";

const themes = { day, night } as const;
const text = ["color.ink", "color.muted", "color.accent.text"];
const textOn = ["color.page", "color.layer.0", "color.layer.1", "color.layer.2", "color.layer.3", "color.well"];
const layers = ["color.page", "color.layer.0", "color.layer.1", "color.layer.2", "color.layer.3", "color.layer.4"];

type Pair = [theme: string, fg: string, bg: string, min: number];
const pairs: Pair[] = [];
for (const theme of Object.keys(themes)) {
  for (const fg of text) for (const bg of textOn) pairs.push([theme, fg, bg, 4.5]);
  pairs.push([theme, "color.ink", "color.layer.4", 4.5]);
  pairs.push([theme, "color.accent.onFill", "color.accent.fill", 4.5]);
  for (const bg of layers) pairs.push([theme, "color.focus", bg, 3]);
}

test("known ratio: black on white is 21", () => {
  expect(contrastRatio("#000000", "#ffffff")).toBeCloseTo(21, 1);
});

test.each(pairs)("%s: %s on %s is at least %d:1", (theme, fg, bg, min) => {
  const t = themes[theme as keyof typeof themes];
  expect(contrastRatio(t[fg]!, t[bg]!)).toBeGreaterThanOrEqual(min);
});
