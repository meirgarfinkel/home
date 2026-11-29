// SPDX-License-Identifier: AGPL-3.0-or-later
import {
  clampPan,
  dragOutcome,
  FITTED,
  fitScale,
  maxZoom,
  oneToOne,
  preloadsFull,
  slideOutcome,
  wantsFull,
  wheelFactor,
  zoomAround,
} from "../src/viewer/zoom.ts";

const img = { w: 4000, h: 3000 };
const box = { w: 1000, h: 800 };

test("fitted is the whole photo in the box", () => {
  expect(fitScale(img, box)).toBeCloseTo(0.25);
  expect(FITTED).toEqual({ zoom: 1, x: 0, y: 0 });
});

test("zooming keeps the spot under the pointer still", () => {
  const point = { x: 700, y: 300 };
  const before = FITTED;
  const after = zoomAround(before, 2, point, img, box);
  // the image point under the pointer, before and after
  const under = (v: typeof before) => ({
    x: (point.x - box.w / 2 - v.x) / v.zoom,
    y: (point.y - box.h / 2 - v.y) / v.zoom,
  });
  expect(under(after).x).toBeCloseTo(under(before).x);
  expect(under(after).y).toBeCloseTo(under(before).y);
});

test("never smaller than fitted, never beyond 8× the photo's own pixels", () => {
  expect(zoomAround(FITTED, 0.1, { x: 500, y: 400 }, img, box).zoom).toBe(1);
  const max = maxZoom(img, box);
  expect(max).toBeCloseTo(8 / 0.25);
  expect(zoomAround({ zoom: max, x: 0, y: 0 }, 5, { x: 500, y: 400 }, img, box).zoom).toBeCloseTo(max);
});

test("a trackpad's small steps zoom a little, a wheel notch 1.2×", () => {
  expect(wheelFactor(-100)).toBeCloseTo(1.2);
  expect(wheelFactor(100)).toBeCloseTo(1 / 1.2);
  const small = wheelFactor(-4);
  expect(small).toBeGreaterThan(1);
  expect(small).toBeLessThan(1.02);
});

test("panning never shows past the photo's edges", () => {
  const v = clampPan({ zoom: 2, x: 5000, y: -5000 }, img, box);
  // displayed 2000×1500 in a 1000×800 box: at most 500 and 350 off centre
  expect(v.x).toBe(500);
  expect(v.y).toBe(-350);
  expect(clampPan({ zoom: 1, x: 40, y: 40 }, img, box)).toEqual(FITTED);
});

test("100% is the photo's own pixels", () => {
  expect(oneToOne(img, box)).toBeCloseTo(4);
});

test("full resolution is wanted once the photo is shown bigger than the screen image", () => {
  expect(wantsFull(FITTED, img, box, 1, 2048)).toBe(false);
  expect(wantsFull({ zoom: 3, x: 0, y: 0 }, img, box, 1, 2048)).toBe(true); // 3000 px > 2048
  expect(wantsFull({ zoom: 1.5, x: 0, y: 0 }, img, box, 2, 2048)).toBe(true); // a 2× screen
});

test("a drag means a swipe only at fitted zoom", () => {
  expect(dragOutcome([-120, 10], 1)).toBe("next");
  expect(dragOutcome([120, -10], 1)).toBe("prev");
  expect(dragOutcome([10, -120], 1)).toBe("up");
  expect(dragOutcome([-10, 120], 1)).toBe("down");
  expect(dragOutcome([-20, 5], 1)).toBeNull(); // too short: nothing
  expect(dragOutcome([-120, 10], 1.01)).toBe("pan"); // zoomed even a little: it pans
});

test("a drag that had a pinch in it is never a swipe", () => {
  expect(dragOutcome([120, 0], 1, true)).toBeNull();
  expect(dragOutcome([0, 120], 1, true)).toBeNull();
});

test("a photo no bigger than the screen image never wants its full file (the screen image has every pixel)", () => {
  const small = { w: 400, h: 300 };
  expect(wantsFull(FITTED, small, { w: 1024, h: 768 }, 1, 2048)).toBe(false);
  expect(wantsFull({ zoom: 8, x: 0, y: 0 }, small, { w: 1024, h: 768 }, 2, 2048)).toBe(false);
});

test("neighbours are loaded ahead as full photos only where the stage will show them full", () => {
  expect(preloadsFull({ w: 412, h: 915 }, 2.625, 2048)).toBe(false); // a phone: the screen image
  expect(preloadsFull({ w: 915, h: 412 }, 2.625, 2048)).toBe(false); // the phone turned
  expect(preloadsFull({ w: 2560, h: 1440 }, 1, 2048)).toBe(false); // a 1440p monitor
  expect(preloadsFull({ w: 1920, h: 1080 }, 2, 2048)).toBe(true); // a 4K monitor
});

test("a slide goes on past a quarter of the screen, or with a flick; otherwise it springs back", () => {
  expect(slideOutcome(-120, 0, 400)).toBe("next"); // past a quarter, to the left
  expect(slideOutcome(120, 0, 400)).toBe("prev");
  expect(slideOutcome(-60, 0, 400)).toBeNull(); // short and slow: back
  expect(slideOutcome(-60, -0.8, 400)).toBe("next"); // short but flicked
  expect(slideOutcome(-120, 0.8, 400)).toBeNull(); // flicked back the other way
  expect(slideOutcome(-10, -2, 400)).toBeNull(); // a twitch is no flick
});
