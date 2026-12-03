// SPDX-License-Identifier: AGPL-3.0-or-later
import { expect, test } from "vitest";
import { isKept, keepThumb, keptCount } from "../src/timeline/keptThumbs.ts";

test("a thumbnail seen is held, so scrolling back shows it at once (not loaded again)", () => {
  keepThumb("/thumbs/a-256.webp", 3);
  expect(isKept("/thumbs/a-256.webp")).toBe(true);
});

test("only the most recently seen are held, up to the limit", () => {
  for (const n of ["b", "c", "d"]) keepThumb(`/thumbs/${n}-256.webp`, 3);
  keepThumb("/thumbs/b-256.webp", 3); // b seen again: newest
  keepThumb("/thumbs/e-256.webp", 3);
  expect(keptCount()).toBe(3);
  expect(isKept("/thumbs/c-256.webp")).toBe(false);
  expect(["b", "d", "e"].every((n) => isKept(`/thumbs/${n}-256.webp`))).toBe(true);
});
