// SPDX-License-Identifier: Apache-2.0
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { base, day, night } from "../dist/tokens.js";

const css = readFileSync(resolve(process.cwd(), "dist/tokens.css"), "utf8");

test("day and night define the same tokens", () => {
  expect(Object.keys(night).sort()).toEqual(Object.keys(day).sort());
});

test("spec values come through", () => {
  expect(day["color.layer.0"]).toBe("#e9ebed");
  expect(night["color.layer.0"]).toBe("#1b1c21");
  expect(day["color.page"]).toBe("#dadbdd");
  expect(night["color.page"]).toBe("#1f2124");
  expect(day["color.accent.fill"]).toBe("#ad552b");
  expect(night["color.accent.text"]).toBe("#efb08c");
  expect(day["color.focus"]).toBe("#3a7fc2");
  expect(night["color.focus"]).toBe("#8cc2f0");
  expect(base["motion.release"]).toBe("160ms");
  expect(base["motion.squish"]).toBe("0.95");
});

test("css has day on :root and night for the attribute and the system setting", () => {
  expect(css).toMatch(/:root\s*\{[^}]*--ds-color-layer-0:\s*#e9ebed/);
  expect(css).toMatch(/:root\[data-theme="night"\]\s*\{[^}]*--ds-color-layer-0:\s*#1b1c21/);
  expect(css).toMatch(
    /@media \(prefers-color-scheme: dark\)\s*\{\s*:root:not\(\[data-theme="day"\]\)\s*\{[^}]*--ds-color-layer-0:\s*#1b1c21/,
  );
});

// The page's anodized-aluminium grain, as the owner tuned it: one frequency (two stretch it into streaks), filtered
// in sRGB (linearRGB lightens it), averaged to opaque grey, then its contrast stretched.
test.each([
  ["day", day, "7", "3", "-1", "0.2"],
  ["night", night, "4", "4", "-1.5", "0.23"],
])("the page's grain by %s", (_, t, seed, slope, intercept, opacity) => {
  const image = t["texture.page.image"]!;
  expect(t["texture.page.blend"]).toBe("overlay");
  expect(image).toContain("color-interpolation-filters='sRGB'");
  expect(image).toContain(`type='fractalNoise' baseFrequency='0.75' numOctaves='2' seed='${seed}'`);
  expect(image).toContain("values='0.33 0.33 0.33 0 0 0.33 0.33 0.33 0 0 0.33 0.33 0.33 0 0 0 0 0 0 1'");
  for (const f of ["R", "G", "B"])
    expect(image).toContain(`feFunc${f} type='linear' slope='${slope}' intercept='${intercept}'`);
  expect(image).toContain(`opacity='${opacity}'`);
  expect(image).not.toContain("#");
});
