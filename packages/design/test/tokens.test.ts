// SPDX-License-Identifier: Apache-2.0
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { day, night, base } from "../dist/tokens.js";

const css = readFileSync(resolve(process.cwd(), "dist/tokens.css"), "utf8");

test("day and night define the same tokens", () => {
  expect(Object.keys(night).sort()).toEqual(Object.keys(day).sort());
});

test("spec values come through", () => {
  expect(day["color.layer.0"]).toBe("#e6e8ea");
  expect(night["color.layer.0"]).toBe("#0e0f11");
  expect(day["color.accent.fill"]).toBe("#ad552b");
  expect(night["color.accent.text"]).toBe("#efb08c");
  expect(day["color.focus"]).toBe("#3a7fc2");
  expect(night["color.focus"]).toBe("#8cc2f0");
  expect(base["motion.release"]).toBe("160ms");
  expect(base["motion.squish"]).toBe("0.95");
});

test("css has day on :root and night for the attribute and the system setting", () => {
  expect(css).toMatch(/:root\s*\{[^}]*--ds-color-layer-0:\s*#e6e8ea/);
  expect(css).toMatch(/:root\[data-theme="night"\]\s*\{[^}]*--ds-color-layer-0:\s*#0e0f11/);
  expect(css).toMatch(
    /@media \(prefers-color-scheme: dark\)\s*\{\s*:root:not\(\[data-theme="day"\]\)\s*\{[^}]*--ds-color-layer-0:\s*#0e0f11/,
  );
});
