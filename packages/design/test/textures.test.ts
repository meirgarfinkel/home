// SPDX-License-Identifier: Apache-2.0
import { readFileSync } from "node:fs";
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
  expect([png.width, png.height]).toEqual([TEXTURES.fibre.size, TEXTURES.fibre.size]);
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

// A tight, matte grain: every pixel differs from its neighbour (no soft blobs), within a narrow band.
function alphas(opts: (typeof TEXTURES)[keyof typeof TEXTURES]) {
  const png = PNG.sync.read(makeNoiseTile(opts));
  const a: number[] = [];
  for (let i = 3; i < png.data.length; i += 4) a.push(png.data[i]!);
  return { a, width: png.width };
}

for (const name of ["grain", "control"] as const) {
  test(`the ${name} texture is a pixel-fine, even texture`, () => {
    const { a, width } = alphas(TEXTURES[name]);
    let diff = 0;
    for (let i = 0; i < a.length - 1; i++) if ((i + 1) % width) diff += Math.abs(a[i + 1]! - a[i]!);
    const meanNeighbourDiff = diff / (a.length - a.length / width);
    const spread = Math.max(...a) - Math.min(...a);
    expect(meanNeighbourDiff).toBeGreaterThan(0.25 * spread);
    expect(spread).toBeLessThanOrEqual(Math.ceil(0.55 * TEXTURES[name].alpha * 255));
  });
}

test("the fibre is woven: it runs across and down about equally", () => {
  const { a, width } = alphas(TEXTURES.fibre);
  const height = a.length / width;
  let across = 0;
  let down = 0;
  for (let y = 0; y < height - 1; y++)
    for (let x = 0; x < width - 1; x++) {
      across += Math.abs(a[y * width + x + 1]! - a[y * width + x]!);
      down += Math.abs(a[(y + 1) * width + x]! - a[y * width + x]!);
    }
  expect(across / down).toBeGreaterThan(0.8);
  expect(across / down).toBeLessThan(1.25);
});

// Committed for the Android build, which has no Node. After changing TEXTURES: pnpm build:textures:android
for (const [name, opts] of Object.entries(TEXTURES)) {
  test(`Android's copy of the ${name} texture is the current one`, () => {
    const copy = PNG.sync.read(readFileSync(`${import.meta.dirname}/../android/res/drawable-nodpi/paper_${name}.png`));
    expect(copy.data.equals(PNG.sync.read(makeNoiseTile(opts)).data)).toBe(true);
  });
}
