// SPDX-License-Identifier: AGPL-3.0-or-later
import {
  clampPan,
  dragOutcome,
  FITTED,
  fitScale,
  maxZoom,
  needPx,
  oneToOne,
  sharpLevel,
  slideOutcome,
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

test("a slide goes on past a quarter of the screen, or with a flick; otherwise it springs back", () => {
  expect(slideOutcome(-120, 0, 400)).toBe("next"); // past a quarter, to the left
  expect(slideOutcome(120, 0, 400)).toBe("prev");
  expect(slideOutcome(-60, 0, 400)).toBeNull(); // short and slow: back
  expect(slideOutcome(-60, -0.8, 400)).toBe("next"); // short but flicked
  expect(slideOutcome(-120, 0.8, 400)).toBeNull(); // flicked back the other way
  expect(slideOutcome(-10, -2, 400)).toBeNull(); // a twitch is no flick
});

test("the sharp image is the smallest size that covers what the screen shows", () => {
  const camera = { w: 4032, h: 3024 };
  expect(sharpLevel(needPx(FITTED, camera, { w: 360, h: 678 }, 3), camera)).toBe(1440); // a phone: ~1,080 px
  expect(sharpLevel(needPx(FITTED, camera, { w: 1280, h: 800 }, 1), camera)).toBe(1440); // a laptop: ~1,067
  expect(sharpLevel(needPx(FITTED, camera, { w: 2560, h: 1440 }, 1), camera)).toBe(2048); // 1,920
  expect(sharpLevel(needPx(FITTED, camera, { w: 1920, h: 1080 }, 2), camera)).toBe("full"); // a 4K screen
  expect(sharpLevel(3000, { w: 1600, h: 1200 })).toBe(2048); // 2,048 already holds every pixel of it
});

test("zooming steps up through the sizes, the full photo last", () => {
  const camera = { w: 4032, h: 3024 };
  const phone = { w: 360, h: 678 };
  expect(sharpLevel(needPx({ zoom: 1.5, x: 0, y: 0 }, camera, phone, 3), camera)).toBe(2048); // ~1,620 px
  expect(sharpLevel(needPx({ zoom: 2, x: 0, y: 0 }, camera, phone, 3), camera)).toBe("full"); // ~2,160 px
});
