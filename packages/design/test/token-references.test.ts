// SPDX-License-Identifier: Apache-2.0
// Every CSS variable the package uses is defined by the token build; night sets the browser's colour scheme.
import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";

const root = process.cwd();
const tokensCss = readFileSync(resolve(root, "dist/tokens.css"), "utf8");
const defined = new Set([...tokensCss.matchAll(/(--ds-[a-z0-9-]+):/g)].map((m) => m[1]));
const cssFiles = [
  "dist/tokens.css",
  "src/base.css",
  "style-page/style-page.css",
  ...readdirSync(resolve(root, "src/components"))
    .filter((f) => f.endsWith(".css"))
    .map((f) => `src/components/${f}`),
];

test.each(cssFiles)("every variable %s uses is defined", (file) => {
  const css = readFileSync(resolve(root, file), "utf8");
  const used = [...css.matchAll(/var\((--ds-[a-z0-9-]+)/g)].map((m) => m[1]!);
  expect(used.filter((v) => !defined.has(v))).toEqual([]);
});

test("day is a light colour scheme and night a dark one", () => {
  expect(tokensCss).toMatch(/:root\s*\{[^}]*color-scheme:\s*light/);
  expect(tokensCss).toMatch(/:root\[data-theme="night"\]\s*\{[^}]*color-scheme:\s*dark/);
  expect(tokensCss).toMatch(/:root:not\(\[data-theme="day"\]\)\s*\{[^}]*color-scheme:\s*dark/);
});

test("the shared focus ring never outranks a component's own rule", () => {
  const base = readFileSync(resolve(root, "src/base.css"), "utf8");
  expect(base).toMatch(/:where\(\[data-focus-visible\],\s*\.is-focus-visible\)/);
});
