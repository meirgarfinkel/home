// SPDX-License-Identifier: Apache-2.0
// Component CSS takes colours, durations and corner radii only from tokens.
import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";

const dir = resolve(process.cwd(), "src/components");
const files = readdirSync(dir).filter((f) => f.endsWith(".css"));

function strip(css: string): string {
  return css.replace(/\/\*[\s\S]*?\*\//g, "").replace(/var\([^)]*\)/g, "var()");
}

const named = /(?<![-\w])(red|green|blue|black|white|gray|grey|orange|yellow|purple|pink|brown)(?![-\w])/i;

test.each(files)("%s uses no colour literal", (file) => {
  const css = strip(readFileSync(resolve(dir, file), "utf8"));
  expect(css).not.toMatch(/#[0-9a-f]{3,8}\b/i);
  expect(css).not.toMatch(/\b(rgba?|hsla?)\(/i);
  expect(css).not.toMatch(named);
});

test.each(files)("%s uses no duration literal", (file) => {
  const css = strip(readFileSync(resolve(dir, file), "utf8"));
  expect(css).not.toMatch(/\b\d+(\.\d+)?m?s\b/);
});

test.each(files)("%s takes every corner radius from a token", (file) => {
  const css = strip(readFileSync(resolve(dir, file), "utf8"));
  for (const m of css.matchAll(/border-radius:\s*([^;]+);/g)) expect(m[1]!.trim()).toMatch(/^(var\(\)|inherit)$/);
});
