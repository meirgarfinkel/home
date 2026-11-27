// SPDX-License-Identifier: Apache-2.0
import { applyTheme } from "../src/theme.ts";

test("night sets the attribute", () => {
  applyTheme("night");
  expect(document.documentElement.getAttribute("data-theme")).toBe("night");
});

test("day sets the attribute", () => {
  applyTheme("day");
  expect(document.documentElement.getAttribute("data-theme")).toBe("day");
});

test("system removes the attribute", () => {
  applyTheme("night");
  applyTheme("system");
  expect(document.documentElement.hasAttribute("data-theme")).toBe(false);
});
