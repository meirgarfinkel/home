// SPDX-License-Identifier: Apache-2.0
import { PNG } from "pngjs";
import { makeNoiseTile, noiseAt, TEXTURES } from "../scripts/make-textures.ts";

const grain = TEXTURES.grain;

test("the same options give identical bytes", () => {
  expect(makeNoiseTile(grain).equals(makeNoiseTile(grain))).toBe(true);
});

test("a different seed gives different bytes", () => {
  expect(makeNoiseTile(grain).equals(makeNoiseTile({ ...grain, seed: grain.seed + 1 }))).toBe(false);
});

test("the tile has the requested size", () => {
  const png = PNG.sync.read(makeNoiseTile(TEXTURES.fibre));
  expect([png.width, png.height]).toEqual([420, 420]);
});

test("tiles repeat without a seam", () => {
  for (const opts of Object.values(TEXTURES)) {
    for (const y of [0, 7, opts.size - 1]) {
      expect(noiseAt(opts.size, y, opts)).toBeCloseTo(noiseAt(0, y, opts), 10);
      expect(noiseAt(y, opts.size, opts)).toBeCloseTo(noiseAt(y, 0, opts), 10);
    }
  }
});

test("the grain's average alpha is in a sensible range", () => {
  const png = PNG.sync.read(makeNoiseTile(grain));
  let sum = 0;
  for (let i = 3; i < png.data.length; i += 4) sum += png.data[i]!;
  const mean = sum / (png.width * png.height);
  expect(mean).toBeGreaterThan(0.1 * grain.alpha * 255);
  expect(mean).toBeLessThan(0.6 * grain.alpha * 255);
});
