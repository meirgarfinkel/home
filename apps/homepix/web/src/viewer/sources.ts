// SPDX-License-Identifier: AGPL-3.0-or-later
// Where a photo's images are, and which to load: a small preview (480 px, made while indexing) shows at once;
// the sharp image is the smallest size that covers what the screen shows (zoom.ts `sharpLevel`).
import { FITTED, type Level, needPx, type Size, sharpLevel } from "./zoom.ts";

type Item = { id: number; fingerprint: string };

const base = (it: Item) => `/media/${it.id}/screen/${it.fingerprint}`;
export const screenSrc = base; // 2,048 px (also a video's poster)
export const previewSrc = (it: Item) => `${base(it)}?size=480`;
export const fullSrc = (it: Item) => `/media/${it.id}/full/${it.fingerprint}`;
export const levelSrc = (it: Item, level: Level) =>
  level === "full" ? fullSrc(it) : level === 2048 ? base(it) : `${base(it)}?size=${level}`;

/** Before the item's info says its pixels, its proportions (from the month list) at a camera's size. */
export const SHAPE_GUESS = 4096;
export function shapeSize([w, h]: [number, number]): Size {
  const k = SHAPE_GUESS / Math.max(w, h, 1);
  return { w: Math.round(w * k), h: Math.round(h * k) };
}

export const dpr = () => window.devicePixelRatio || 1;
export const screenBox = (): Size => ({ w: window.innerWidth, h: window.innerHeight });

/** The sharp image a photo opens with, fitted in `box`; never the full file where there is none. */
export function firstLevel(size: Size, box: Size, canFull = true): Level {
  const level = sharpLevel(needPx(FITTED, size, box, dpr()), size);
  return level === "full" && !canFull ? 2048 : level;
}

/** A finger (or mouse) went down on a tile: start loading its preview and sharp image now, ~0.1 s before the
 * tap is a tap. As images, so the browser shares each download with the viewer's image of the same file (a
 * fetch() would be downloaded again). If it turns out to be a scroll, the browser cancels the pointer and
 * emptying the images cancels their downloads. */
let primed: HTMLImageElement[] = [];
export function primeOpen(it: Item & { kind: string; shape: [number, number] }) {
  const urls = [previewSrc(it)];
  if (it.kind !== "v") urls.push(levelSrc(it, firstLevel(shapeSize(it.shape), screenBox())));
  primed = urls.map((url) => {
    const img = new Image();
    img.fetchPriority = "high";
    img.src = url;
    return img;
  });
  const mine = primed;
  const cancel = () => {
    for (const img of mine) img.src = "";
  };
  const done = () => window.removeEventListener("pointercancel", cancel);
  window.addEventListener("pointercancel", cancel, { once: true });
  window.addEventListener("pointerup", done, { once: true });
}
