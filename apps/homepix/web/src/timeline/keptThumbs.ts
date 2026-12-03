// SPDX-License-Identifier: AGPL-3.0-or-later
// The thumbnails seen most recently, held in memory: the grid only draws the rows on screen, and a thumbnail no
// longer held anywhere drops out of the browser's memory, so scrolling back loaded and drew it again (on a phone,
// a blank screen for a moment each time). ~15 KB each.
const LIMIT = 1500;
const kept = new Map<string, HTMLImageElement>();

export function keepThumb(src: string, limit = LIMIT): void {
  const img = kept.get(src) ?? new Image();
  if (!img.src) img.src = src; // (the same address: from the browser's memory, not fetched again)
  kept.delete(src);
  kept.set(src, img);
  while (kept.size > limit) kept.delete(kept.keys().next().value!);
}

export const isKept = (src: string) => kept.has(src);
export const keptCount = () => kept.size;
