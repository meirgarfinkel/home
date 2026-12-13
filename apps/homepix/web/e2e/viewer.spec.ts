// SPDX-License-Identifier: AGPL-3.0-or-later
// The viewer in a real browser, on the small synthetic library (with six camera-sized photos).
import { readFileSync } from "node:fs";
import { devices, expect, type Page, test } from "@playwright/test";
import { INFO } from "../playwright.config.ts";

type Info = { big: number[]; videos: number[] };
const info = (): Info => JSON.parse(readFileSync(INFO, "utf8"));
const SLOWER = process.env.CI ? 2 : 1;

/** The viewer's photo is on screen, sharp (its sharp image arrived and shown; not just the preview). */
const photoShown = (wanted: number) =>
  [...document.querySelectorAll<HTMLImageElement>(`.hp-stage img[src^="/media/${wanted}/"]`)].some(
    (img) =>
      !img.src.includes("size=480") &&
      img.complete &&
      img.naturalWidth > 0 &&
      getComputedStyle(img).visibility === "visible",
  );

async function openTile(page: Page, id: number) {
  await page.goto("/");
  const tile = page.locator(`.hp-tile[data-id="${id}"]`);
  await tile.scrollIntoViewIfNeeded();
  await tile.click();
}

test("a tile opens its photo, the arrows move, Escape returns to the same place", async ({ page }) => {
  const first = info().big[0]!;
  await page.goto("/");
  const grid = page.locator(".hp-grid");
  await page.locator(`.hp-tile[data-id="${first}"]`).scrollIntoViewIfNeeded();
  const scrolled = await grid.evaluate((g) => g.scrollTop);
  await page.locator(`.hp-tile[data-id="${first}"]`).click();
  await expect(page).toHaveURL(new RegExp(`/photo/${first}$`));
  await page.waitForFunction(photoShown, first);
  await page.keyboard.press("ArrowRight");
  await expect(page).not.toHaveURL(new RegExp(`/photo/${first}$`));
  await page.keyboard.press("ArrowLeft");
  await expect(page).toHaveURL(new RegExp(`/photo/${first}$`));
  await page.keyboard.press("Escape");
  await expect(page).toHaveURL(/\/$/);
  expect(await grid.evaluate((g) => g.scrollTop)).toBe(scrolled);
});

test("closing after moving on leaves the timeline at the last photo seen", async ({ page }) => {
  const first = info().big[0]!;
  await openTile(page, first);
  await page.waitForFunction(photoShown, first);
  await page.keyboard.press("End"); // the library's last photo: far down the timeline
  await expect(page).not.toHaveURL(new RegExp(`/photo/${first}$`));
  const last = Number(/\/photo\/(\d+)/.exec(page.url())![1]);
  await page.keyboard.press("Escape");
  await expect(page).toHaveURL(/\/$/);
  const tile = page.locator(`.hp-tile[data-id="${last}"]`);
  await expect(tile).toBeInViewport();
});

test("Home and End go to the library's first and last item, across months", async ({ page }) => {
  const first = info().big[0]!;
  await openTile(page, first);
  await page.waitForFunction(photoShown, first);
  await page.keyboard.press("End");
  await expect(page).not.toHaveURL(new RegExp(`/photo/${first}$`));
  const last = page.url();
  await page.keyboard.press("Home");
  await expect(page).toHaveURL(new RegExp(`/photo/${first}$`));
  await page.keyboard.press("End");
  await expect(page).toHaveURL(last);
});

test("the wheel zooms and never changes photo; 0 fits again", async ({ page }) => {
  const id = info().big[0]!;
  await openTile(page, id);
  await page.waitForFunction(photoShown, id);
  const layer = page.locator(".hp-stage__layer");
  const scale = async () => Number(/scale\(([\d.]+)\)/.exec((await layer.getAttribute("style")) ?? "")?.[1]);
  const fitted = await scale();
  await page.mouse.move(640, 360);
  await page.mouse.wheel(0, -300);
  await expect.poll(scale).toBeGreaterThan(fitted * 1.5);
  await expect(page).toHaveURL(new RegExp(`/photo/${id}$`));
  await page.keyboard.press("0");
  await expect.poll(scale).toBeCloseTo(fitted);
});

test("I opens the info beside the photo, with the bar still there", async ({ page }) => {
  const id = info().big[0]!;
  await openTile(page, id);
  await page.waitForFunction(photoShown, id);
  await page.keyboard.press("i");
  const panel = page.getByRole("complementary", { name: "Info" });
  await expect(panel).toBeVisible();
  await expect(panel.getByText("written in the photo (EXIF)")).toBeVisible();
  await expect(page.getByRole("toolbar", { name: "Photo" })).toBeVisible();
  expect((await panel.boundingBox())!.width).toBeLessThanOrEqual(260); // narrow: the photo keeps the room
  await page.mouse.click(300, 360); // on the computer a click on the photo keeps it
  await expect(panel).toBeVisible();
});

test("a video the browser can't play says so", async ({ page }) => {
  await page.goto(`/photo/${info().videos[0]}`);
  await expect(page.getByText("This video can't play in this browser.")).toBeVisible({ timeout: 10_000 });
});

test("opening a camera-sized photo and moving to the next is quick", async ({ page }) => {
  const a = info().big[0]!;
  await page.goto("/");
  await page.locator(`.hp-tile[data-id="${a}"]`).scrollIntoViewIfNeeded();
  let start = Date.now();
  await page.locator(`.hp-tile[data-id="${a}"]`).click();
  await page.waitForFunction(photoShown, a, { polling: "raf" });
  const open = Date.now() - start;
  await page.waitForTimeout(500); // the neighbours load ahead
  start = Date.now();
  await page.keyboard.press("ArrowRight");
  await expect(page).not.toHaveURL(new RegExp(`/photo/${a}$`));
  const b = Number(/\/photo\/(\d+)/.exec(page.url())![1]);
  await page.waitForFunction(photoShown, b, { polling: "raf" });
  const move = Date.now() - start;
  console.log(`open a photo: ${open} ms (target ${300 * SLOWER}); next: ${move} ms (target ${100 * SLOWER})`);
  expect(open).toBeLessThanOrEqual(300 * SLOWER);
  expect(move).toBeLessThanOrEqual(100 * SLOWER);
});

/** A short WebM made by the browser itself (Playwright's Chromium plays WebM, not the H.264 phones make). */
async function playableVideo(page: Page): Promise<Buffer> {
  const b64 = await page.evaluate(async () => {
    const c = document.createElement("canvas");
    c.width = 320;
    c.height = 240;
    const g = c.getContext("2d")!;
    const rec = new MediaRecorder(c.captureStream(30), { mimeType: "video/webm" });
    const chunks: Blob[] = [];
    rec.ondataavailable = (e) => chunks.push(e.data);
    rec.start();
    for (let f = 0; f < 150; f++) {
      g.fillStyle = `hsl(${f * 4},60%,50%)`;
      g.fillRect(0, 0, 320, 240);
      await new Promise((r) => setTimeout(r, 33));
    }
    rec.stop();
    await new Promise((r) => {
      rec.onstop = r;
    });
    const bytes = new Uint8Array(await new Blob(chunks).arrayBuffer());
    let s = "";
    for (const x of bytes) s += String.fromCharCode(x);
    return btoa(s);
  });
  return Buffer.from(b64, "base64");
}

test("a video plays; with its controls faded, one Space pauses it", async ({ page }) => {
  await page.goto("/");
  const webm = await playableVideo(page);
  await page.route(/\/media\/\d+\/video$/, (r) => r.fulfill({ body: webm, contentType: "video/webm" }));
  await page.goto(`/photo/${info().videos[0]}`);
  const video = page.locator("video");
  await page.keyboard.press(" "); // (the test browser blocks autoplay with sound: start it by hand)
  await expect.poll(() => video.evaluate((v: HTMLVideoElement) => !v.paused)).toBe(true);
  await expect(page.locator(".hp-video__controls.is-hidden")).toHaveCount(1, { timeout: 5_000 });
  await page.keyboard.press(" ");
  await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.paused), { timeout: 1_000 }).toBe(true);
});

test("with the bar faded, one I opens the info", async ({ page }) => {
  const id = info().big[0]!;
  await openTile(page, id);
  await page.waitForFunction(photoShown, id);
  await expect(page.locator(".hp-viewer-bar.is-hidden")).toHaveCount(1, { timeout: 5_000 });
  await page.keyboard.press("i");
  await expect(page.getByRole("complementary", { name: "Info" })).toBeVisible({ timeout: 1_000 });
});

test("with the bar faded, one + zooms", async ({ page }) => {
  const id = info().big[0]!;
  await openTile(page, id);
  await page.waitForFunction(photoShown, id);
  const layer = page.locator(".hp-stage__layer");
  const scale = async () => Number(/scale\(([\d.]+)\)/.exec((await layer.getAttribute("style")) ?? "")?.[1]);
  const fitted = await scale();
  await expect(page.locator(".hp-viewer-bar.is-hidden")).toHaveCount(1, { timeout: 5_000 });
  await page.keyboard.press("+");
  await expect.poll(scale, { timeout: 1_000 }).toBeGreaterThan(fitted * 1.2);
});

test("zoomed in, a mouse drag moves the photo", async ({ page }) => {
  const id = info().big[0]!;
  await openTile(page, id);
  await page.waitForFunction(photoShown, id);
  const layer = page.locator(".hp-stage__layer");
  const offset = async () => /translate\((-?[\d.]+)px, (-?[\d.]+)px\)/.exec((await layer.getAttribute("style")) ?? "");
  await page.mouse.move(640, 360);
  await page.mouse.wheel(0, -500);
  await page.waitForTimeout(100);
  const before = await offset();
  await page.mouse.down();
  for (let i = 1; i <= 8; i++) await page.mouse.move(640 + i * 15, 360 + i * 6);
  await page.mouse.up();
  const after = await offset();
  expect(Number(after![1]) - Number(before![1])).toBeGreaterThan(80);
  await expect(page).toHaveURL(new RegExp(`/photo/${id}$`)); // a pan, not a swipe
});

test("the day it was taken is at the top of the viewer", async ({ page }) => {
  await openTile(page, info().big[0]!);
  await expect(page.locator(".hp-viewer-day")).toHaveText(/^(No date|[A-Z][a-z]{2} \d{1,2}, \d{4})$/);
});

test.describe("on a phone", () => {
  const { defaultBrowserType: _, ...pixel } = devices["Pixel 7"];
  test.use(pixel);
  test("a video's controls sit above Share and Delete, not over them", async ({ page }) => {
    await page.goto("/");
    const webm = await playableVideo(page);
    await page.route(/\/media\/\d+\/video$/, (r) => r.fulfill({ body: webm, contentType: "video/webm" }));
    await page.goto(`/photo/${info().videos[0]}`);
    const controls = page.locator(".hp-video__controls");
    const actions = page.locator(".hp-viewer-actions button").last();
    await expect(controls).toBeVisible();
    await expect(actions).toBeVisible();
    const c = (await controls.boundingBox())!;
    const a = (await actions.boundingBox())!;
    expect(c.y + c.height).toBeLessThanOrEqual(a.y);
  });

  test("opening a photo and moving on downloads no full photos, and nothing twice", async ({ page }) => {
    const fulls: string[] = [];
    const asked = new Map<string, number>();
    page.on("request", (r) => {
      if (r.url().includes("/full/")) fulls.push(r.url());
      if (r.url().includes("/media/")) asked.set(r.url(), (asked.get(r.url()) ?? 0) + 1);
    });
    const id = info().big[0]!;
    await openTile(page, id);
    await page.waitForFunction(photoShown, id);
    await page.waitForTimeout(800); // the neighbours load ahead
    expect(fulls).toEqual([]);
    expect([...asked].filter(([, n]) => n > 1)).toEqual([]); // touch-loading and the viewer share one download
  });

  test("a drag slides the photo with the next one beside it; past a quarter it moves on, short it springs back", async ({
    page,
  }) => {
    const id = info().big[0]!;
    await openTile(page, id);
    await page.waitForFunction(photoShown, id);
    const box = (await page.locator(".hp-viewer").boundingBox())!;
    const y = box.y + box.height / 2;
    const x0 = box.x + box.width * 0.8;
    const strip = page.locator(".hp-strip");
    const shift = async () =>
      Number(/translateX\((-?[\d.]+)px\)/.exec((await strip.getAttribute("style")) ?? "")?.[1] ?? 0);
    // short: follows the finger, then springs back
    await page.mouse.move(x0, y);
    await page.mouse.down();
    await page.mouse.move(x0 - 40, y, { steps: 4 });
    expect(await shift()).toBeLessThan(-20);
    const next = page.locator(".hp-strip__side.is-next img").first();
    expect((await next.boundingBox())!.x).toBeLessThan(box.x + box.width); // the next photo is coming in
    await page.waitForTimeout(300); // slowly: no flick
    await page.mouse.up();
    await expect.poll(shift).toBe(0);
    await expect(page).toHaveURL(new RegExp(`/photo/${id}$`));
    // far: slides on to the next photo
    await page.mouse.move(x0, y);
    await page.mouse.down();
    await page.mouse.move(x0 - box.width * 0.5, y, { steps: 6 });
    await page.mouse.up();
    await expect(page).not.toHaveURL(new RegExp(`/photo/${id}$`));
    await expect.poll(shift).toBe(0);
  });

  test("the info sheet goes away with a swipe down on it, or a tap on the photo", async ({ page }) => {
    const id = info().big[0]!;
    await openTile(page, id);
    await page.waitForFunction(photoShown, id);
    const vp = page.viewportSize()!;
    const swipe = async (y0: number, y1: number) => {
      await page.mouse.move(vp.width / 2, y0);
      await page.mouse.down();
      await page.mouse.move(vp.width / 2, y1, { steps: 6 });
      await page.mouse.up();
    };
    const sheet = page.getByRole("complementary", { name: "Info" });
    await swipe(vp.height * 0.7, vp.height * 0.3);
    await expect(sheet).toBeVisible();
    const top = (await sheet.boundingBox())!.y;
    await swipe(top + 30, top + 200); // down, on the sheet itself
    await expect(sheet).toHaveCount(0);
    await swipe(vp.height * 0.7, vp.height * 0.3);
    await expect(sheet).toBeVisible();
    await page.mouse.click(vp.width / 2, 150); // a tap on the photo
    await expect(sheet).toHaveCount(0);
    await expect(page).toHaveURL(new RegExp(`/photo/${id}$`)); // still on the photo
  });

  test("a back arrow, and Faces and Delete (Share where the browser can) along the bottom; a swipe up brings the info", async ({
    page,
  }) => {
    const id = info().big[0]!;
    await openTile(page, id);
    await page.waitForFunction(photoShown, id);
    const dialog = page.getByRole("dialog", { name: "Photo" });
    // (Rotate comes with the photo's details, where it can be turned: wait for them, or the list races them)
    const canRotate = ((await (await page.request.get(`/api/item/${id}`)).json()) as { canRotate?: boolean }).canRotate;
    await expect(dialog.getByRole("button", { name: "Rotate" })).toHaveCount(canRotate ? 1 : 0);
    const buttons = await dialog.getByRole("button").evaluateAll((bs) => bs.map((b) => b.getAttribute("aria-label")));
    expect(buttons.filter((b) => b !== "Share")).toEqual(["Back", "Faces", ...(canRotate ? ["Rotate"] : []), "Delete"]);
    const box = (await page.locator(".hp-stage").boundingBox())!;
    const x = box.x + box.width / 2;
    await page.mouse.move(x, box.y + box.height * 0.7);
    await page.mouse.down();
    await page.mouse.move(x, box.y + box.height * 0.3, { steps: 6 });
    await page.mouse.up();
    await expect(page.getByRole("complementary", { name: "Info" })).toBeVisible();
  });
});
