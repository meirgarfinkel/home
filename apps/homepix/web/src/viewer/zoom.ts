// SPDX-License-Identifier: AGPL-3.0-or-later
// The viewer's zoom and pan as plain arithmetic. A view is a zoom relative to fitted (1 = the whole photo in
// the box) and the photo's centre offset from the box's centre, in screen pixels.

export type Size = { w: number; h: number };
export type View = { zoom: number; x: number; y: number };
export type DragOutcome = "next" | "prev" | "up" | "down" | "pan" | null;

export const FITTED: View = { zoom: 1, x: 0, y: 0 };
const MAX_PIXELS = 8; // up to 8× the photo's own pixels
const NOTCH = 100; // one mouse-wheel notch, in deltaY pixels
const SWIPE = 60; // the least drag that's a swipe, in pixels

export function fitScale(img: Size, box: Size): number {
  return Math.min(box.w / img.w, box.h / img.h);
}

export function maxZoom(img: Size, box: Size): number {
  return Math.max(1, MAX_PIXELS / fitScale(img, box));
}

/** The zoom at which one photo pixel is one screen pixel (100%). */
export function oneToOne(img: Size, box: Size): number {
  return 1 / fitScale(img, box);
}

export function clampPan(v: View, img: Size, box: Size): View {
  const scale = fitScale(img, box) * v.zoom;
  const limX = Math.max(0, (img.w * scale - box.w) / 2);
  const limY = Math.max(0, (img.h * scale - box.h) / 2);
  return { zoom: v.zoom, x: Math.min(limX, Math.max(-limX, v.x)) || 0, y: Math.min(limY, Math.max(-limY, v.y)) || 0 };
}

/** Zoom by a factor, keeping the photo's spot under `point` (box coordinates) where it is. */
export function zoomAround(v: View, factor: number, point: { x: number; y: number }, img: Size, box: Size): View {
  const zoom = Math.min(maxZoom(img, box), Math.max(1, v.zoom * factor));
  const px = point.x - box.w / 2;
  const py = point.y - box.h / 2;
  const k = zoom / v.zoom;
  return clampPan({ zoom, x: px - (px - v.x) * k, y: py - (py - v.y) * k }, img, box);
}

/** A wheel turn as a zoom factor: 1.2× a notch, a little for a trackpad's small steps. */
export function wheelFactor(deltaY: number): number {
  return 1.2 ** (-deltaY / NOTCH);
}

/** A photo's sharp image: 1,440 px (enough for a phone), 2,048 px, or its full file. */
export type Level = 1440 | 2048 | "full";
const LEVELS = [1440, 2048] as const;

/** How many device pixels the photo's long side covers on screen. */
export function needPx(v: View, img: Size, box: Size, dpr: number): number {
  return Math.max(img.w, img.h) * fitScale(img, box) * v.zoom * dpr;
}

/** The smallest sharp image that covers what's shown: 1,440 on a phone, 2,048 on most computers, the full
 * file only past that (and only if the photo is bigger than 2,048, else 2,048 already has every pixel). */
export function sharpLevel(need: number, img: Size): Level {
  for (const level of LEVELS) if (need <= level) return level;
  return Math.max(img.w, img.h) > 2048 ? "full" : 2048;
}

export const levelRank = (l: Level) => (l === "full" ? 3 : l === 2048 ? 2 : 1);

/** What a finished drag means: a swipe only at fitted zoom; zoomed in, even a little, it pans. A drag that had
 * a pinch in it (two fingers, one lifted first) is never a swipe. */
export function dragOutcome([mx, my]: [number, number], zoom: number, pinched = false): DragOutcome {
  if (pinched) return null;
  if (zoom > 1.001) return "pan";
  if (Math.max(Math.abs(mx), Math.abs(my)) < SWIPE) return null;
  if (Math.abs(mx) >= Math.abs(my)) return mx < 0 ? "next" : "prev";
  return my < 0 ? "up" : "down";
}

const FLICK = 0.4; // px/ms: a release this fast is a flick
const TWITCH = 20; // px: less than this is never a slide

/** Where a sideways slide ends on release: on to the next or previous photo past a quarter of the screen, or
 * with a flick that way; otherwise (short and slow, or flicked back) it springs back. */
export function slideOutcome(mx: number, vx: number, width: number): "next" | "prev" | null {
  if (Math.abs(mx) < TWITCH) return null;
  const way = mx < 0 ? "next" : "prev";
  if (Math.abs(vx) > FLICK) return Math.sign(vx) === Math.sign(mx) ? way : null;
  return Math.abs(mx) > width / 4 ? way : null;
}
