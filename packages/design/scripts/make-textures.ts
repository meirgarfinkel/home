// SPDX-License-Identifier: Apache-2.0
// The paper textures, made once at build time: tileable fractal value noise drawn as black with alpha,
// seeded so every build gives the same bytes. Writes textures/grain.png, fibre.png and control.png.
import { mkdirSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { PNG } from "pngjs";

export type NoiseOptions = {
  size: number;
  frequencyX: number;
  frequencyY: number;
  octaves: number;
  seed: number;
  alpha: number;
  /** The pixels' colour (0–255 grey); the noise only sets their alpha. */
  grey?: number;
};

// Values from docs/DESIGN-SYSTEM.md ("Texture").
export const TEXTURES = {
  grain: { size: 160, frequencyX: 0.85, frequencyY: 0.85, octaves: 3, seed: 1, alpha: 0.55 },
  fibre: { size: 420, frequencyX: 0.012, frequencyY: 0.045, octaves: 4, seed: 7, alpha: 0.5, grey: 92 },
  control: { size: 120, frequencyX: 1.1, frequencyY: 1.1, octaves: 2, seed: 3, alpha: 0.5 },
} satisfies Record<string, NoiseOptions>;

// A lattice value in [0, 1) for one cell, from an integer hash of its coordinates (mulberry32's mix).
function lattice(ix: number, iy: number, octave: number, seed: number): number {
  let h = (ix * 374761393 + iy * 668265263 + octave * 2246822519 + seed * 3266489917) | 0;
  h = Math.imul(h ^ (h >>> 15), h | 1);
  h ^= h + Math.imul(h ^ (h >>> 7), h | 61);
  return ((h ^ (h >>> 14)) >>> 0) / 4294967296;
}

const smooth = (t: number) => t * t * (3 - 2 * t);
const mod = (a: number, n: number) => ((a % n) + n) % n;

// The noise at pixel (x, y), in [0, 1]. Each octave's lattice wraps at the tile's edge, so the tile repeats.
export function noiseAt(x: number, y: number, opts: NoiseOptions): number {
  let total = 0;
  let weight = 0;
  for (let o = 0; o < opts.octaves; o++) {
    const cellsX = Math.max(1, Math.round(opts.frequencyX * opts.size)) * 2 ** o;
    const cellsY = Math.max(1, Math.round(opts.frequencyY * opts.size)) * 2 ** o;
    const fx = (x / opts.size) * cellsX;
    const fy = (y / opts.size) * cellsY;
    const x0 = Math.floor(fx);
    const y0 = Math.floor(fy);
    const tx = smooth(fx - x0);
    const ty = smooth(fy - y0);
    const v = (ix: number, iy: number) => lattice(mod(ix, cellsX), mod(iy, cellsY), o, opts.seed);
    const top = v(x0, y0) + (v(x0 + 1, y0) - v(x0, y0)) * tx;
    const bottom = v(x0, y0 + 1) + (v(x0 + 1, y0 + 1) - v(x0, y0 + 1)) * tx;
    const amplitude = 0.5 ** o;
    total += (top + (bottom - top) * ty) * amplitude;
    weight += amplitude;
  }
  return total / weight;
}

// The tile as PNG bytes: grey (black by default) pixels whose alpha is the noise times opts.alpha.
export function makeNoiseTile(opts: NoiseOptions): Buffer {
  const png = new PNG({ width: opts.size, height: opts.size });
  for (let y = 0; y < opts.size; y++) {
    for (let x = 0; x < opts.size; x++) {
      const i = (y * opts.size + x) * 4;
      png.data[i] = png.data[i + 1] = png.data[i + 2] = opts.grey ?? 0;
      png.data[i + 3] = Math.round(noiseAt(x, y, opts) * opts.alpha * 255);
    }
  }
  return PNG.sync.write(png);
}

function main() {
  const dir = new URL("../textures/", import.meta.url).pathname;
  mkdirSync(dir, { recursive: true });
  for (const [name, opts] of Object.entries(TEXTURES)) writeFileSync(`${dir}${name}.png`, makeNoiseTile(opts));
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) main();
