// SPDX-License-Identifier: AGPL-3.0-or-later
// Speed on 250,000 photos, against ADR 0008's starting targets (owned by Claude; the owner's feel can only
// tighten them). CI runners are slower: targets are doubled there. A target missed fails the test.
import { expect, type Page, test } from "@playwright/test";

const SLOWER = process.env.CI ? 2 : 1;
const FIRST_SCREEN = 1000 * SLOWER;
const JUMP = 300 * SLOWER;
const BLANK = 300 * SLOWER;

/** Every tile on screen shows its thumbnail. */
const loaded = () => {
  const el = document.querySelector(".hp-grid");
  if (!el) return false;
  const grid = el.getBoundingClientRect();
  const tiles = [...document.querySelectorAll<HTMLElement>(".hp-tile")].filter((t) => {
    const r = t.getBoundingClientRect();
    return r.bottom > grid.top && r.top < grid.bottom;
  });
  return (
    tiles.length > 0 &&
    tiles.every((t) => {
      const img = t.querySelector("img");
      return img?.complete && img.naturalWidth > 0;
    })
  );
};

async function timed(page: Page, act: () => Promise<unknown>) {
  const start = Date.now();
  await act();
  await page.waitForFunction(loaded, null, { polling: "raf", timeout: 10_000 });
  return Date.now() - start;
}

test("the first screen of thumbnails is quick", async ({ page }) => {
  const ms = await timed(page, () => page.goto("/"));
  console.log(`first screen: ${ms} ms (target ${FIRST_SCREEN})`);
  expect(ms).toBeLessThanOrEqual(FIRST_SCREEN);
});

test("the scrubber jumps to the oldest year quickly", async ({ page }) => {
  await page.goto("/");
  await page.waitForFunction(loaded, null, { polling: "raf" });
  const slider = page.getByRole("slider", { name: "Jump to a date" });
  await slider.focus();
  const ms = await timed(page, () => page.keyboard.press("End"));
  console.log(`jump to the oldest year: ${ms} ms (target ${JUMP})`);
  expect(ms).toBeLessThanOrEqual(JUMP);
});

test("a fast scroll leaves no tile blank for long", async ({ page }) => {
  await page.goto("/");
  await page.waitForFunction(loaded, null, { polling: "raf" });
  const { worst, scrolled, blankFramesSeen } = await page.evaluate(
    () =>
      new Promise<{ worst: number; scrolled: number; blankFramesSeen: number }>((done) => {
        const grid = document.querySelector<HTMLElement>(".hp-grid")!;
        const blankSince = new Map<Element, number>();
        let worst = 0;
        let blankFramesSeen = 0;
        // A fixed number of steps, not a time: a slow machine (CI) draws fewer frames a second, and a time-bound
        // scroll there went less far than the check below (it failed now and then on CI, the app not slower).
        const STEPS = 180; // 120 px a step: 21,600 px, about 7,000 px a second at 60 fps
        let steps = 0;
        let end = 0; // when the scrolling stopped (then 600 ms more of watching)
        const frame = (now: number) => {
          if (steps < STEPS) {
            grid.scrollTop += 120;
            steps++;
          } else if (!end) end = now;
          const box = grid.getBoundingClientRect();
          const seen = new Set<Element>();
          for (const t of grid.querySelectorAll(".hp-tile")) {
            const r = t.getBoundingClientRect();
            if (r.bottom <= box.top || r.top >= box.bottom) continue;
            seen.add(t);
            const img = t.querySelector("img");
            const ok = img?.complete && img.naturalWidth > 0;
            if (ok) blankSince.delete(t);
            else if (!blankSince.has(t)) {
              blankSince.set(t, now);
              blankFramesSeen++;
            } else worst = Math.max(worst, now - blankSince.get(t)!);
          }
          for (const t of [...blankSince.keys()]) if (!seen.has(t)) blankSince.delete(t);
          if (!end || now - end < 600) requestAnimationFrame(frame);
          else done({ worst, scrolled: grid.scrollTop, blankFramesSeen });
        };
        requestAnimationFrame(frame);
      }),
  );
  console.log(
    `fast scroll: ${Math.round(scrolled)} px; tiles seen blank: ${blankFramesSeen}; longest blank: ${Math.round(worst)} ms (target ${BLANK})`,
  );
  expect(scrolled).toBeGreaterThan(15_000); // it really scrolled through many months
  expect(worst).toBeLessThanOrEqual(BLANK);
});
