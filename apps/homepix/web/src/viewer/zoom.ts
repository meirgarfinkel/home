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

/** Whether the photo is shown bigger than the screen image, so its full resolution is worth loading (never for
 * a photo no bigger than the screen image: that already has every pixel). */
export function wantsFull(v: View, img: Size, box: Size, dpr: number, screenMax: number): boolean {
  const longest = Math.max(img.w, img.h);
  return longest > screenMax && longest * fitScale(img, box) * v.zoom * dpr > screenMax;
}

/** What a finished drag means: a swipe only at fitted zoom; zoomed in, even a little, it pans. A drag that had
 * a pinch in it (two fingers, one lifted first) is never a swipe. */
export function dragOutcome([mx, my]: [number, number], zoom: number, pinched = false): DragOutcome {
  if (pinched) return null;
  if (zoom > 1.001) return "pan";
  if (Math.max(Math.abs(mx), Math.abs(my)) < SWIPE) return null;
  if (Math.abs(mx) >= Math.abs(my)) return mx < 0 ? "next" : "prev";
  return my < 0 ? "up" : "down";
}

/** Whether photos load ahead as their full file: only where the stage would show a camera photo (4:3, either
 * way up) bigger than the screen image, as on a 4K monitor; never on a phone (that's megabytes per photo). */
export function preloadsFull(win: Size, dpr: number, screenMax: number): boolean {
  const longest = Math.max(Math.min(win.w, (win.h * 4) / 3), Math.min(win.h, (win.w * 4) / 3));
  return longest * dpr > screenMax;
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
