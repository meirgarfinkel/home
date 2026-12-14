// SPDX-License-Identifier: AGPL-3.0-or-later
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, type Page, test } from "@playwright/test";
import { DATA } from "../playwright.config.ts";

const moves = () => {
  try {
    return readFileSync(join(DATA, "homeview", "moves.txt"), "utf8")
      .trim()
      .split("\n");
  } catch {
    return [];
  }
};

const touch = (page: Page) => page.evaluate(() => matchMedia("(hover: none)").matches);

/** On a phone the controls over the picture show on a tap; elsewhere they're always there. */
async function showControls(page: Page) {
  if (await touch(page)) await page.locator(".hv-video").tap();
}

test("the viewer: the camera's name, sound off with its button, Full, and the joystick", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Nursery" })).toBeVisible();
  await showControls(page);
  await expect(page.getByRole("button", { name: "Sound" })).toHaveAttribute("aria-pressed", "false");
  await expect(page.getByRole("button", { name: "Full screen" })).toBeVisible();
  await expect(page.getByRole("group", { name: /Move the camera/ })).toBeVisible();
});

test("the sound and Full buttons take a click over the playing picture, with no words on them", async ({ page }) => {
  await page.goto("/");
  await showControls(page);
  const sound = page.getByRole("button", { name: "Sound" });
  await expect(sound).toHaveText("");
  await sound.click({ timeout: 3000 }); // (fails if the picture is on top of the button)
  await expect(sound).toHaveAttribute("aria-pressed", "true");
  expect(await page.locator("video").evaluate((v: HTMLVideoElement) => v.muted)).toBe(false);
  const full = page.getByRole("button", { name: "Full screen" });
  await expect(full).toHaveText("");
  await full.click({ timeout: 3000 });
  await expect.poll(() => page.evaluate(() => document.fullscreenElement?.className ?? "")).toBe("hv-viewer");
  await expect(page.getByRole("button", { name: "Exit full screen" })).toBeVisible();
});

test("Full is at the picture's top right, the joystick at its bottom right", async ({ page }) => {
  await page.goto("/");
  await showControls(page);
  const edges = (selector: string) =>
    page.locator(selector).evaluate((e) => {
      const r = e.getBoundingClientRect();
      const v = document.querySelector(".hv-viewer")!.getBoundingClientRect();
      return { top: r.top - v.top, right: v.right - r.right, bottom: v.bottom - r.bottom };
    });
  expect(await edges(".hv-full")).toMatchObject({ top: 12, right: 12 });
  expect(await edges(".hv-stick")).toMatchObject({ right: 12, bottom: 12 });
});

test("on a phone the controls show on a tap and hide by themselves; the picture runs edge to edge", async ({
  page,
}) => {
  await page.goto("/");
  test.skip(!(await touch(page)), "a phone's");
  const sound = page.getByRole("button", { name: "Sound" });
  await expect(sound).toBeHidden();
  await expect(page.getByRole("group", { name: /Move the camera/ })).toBeHidden();
  await page.locator(".hv-video").tap();
  await expect(sound).toBeVisible();
  await expect(page.getByRole("group", { name: /Move the camera/ })).toBeVisible();
  await expect(sound).toBeHidden({ timeout: 6000 }); // (by itself, after a few seconds)
  await page.locator(".hv-video").tap();
  await expect(sound).toBeVisible();
  await page.locator(".hv-video").tap(); // (a second tap hides them at once)
  await expect(sound).toBeHidden({ timeout: 1000 });
  const viewer = page.locator(".hv-viewer");
  const box = await viewer.boundingBox();
  expect(box?.x).toBe(0);
  expect(box?.width).toBe(page.viewportSize()?.width);
  expect(await viewer.evaluate((e) => getComputedStyle(e).borderTopLeftRadius)).toBe("0px");
});

test("on a computer the controls stay", async ({ page }) => {
  await page.goto("/");
  test.skip(await touch(page), "a computer's");
  await page.waitForTimeout(5000);
  await expect(page.getByRole("button", { name: "Sound" })).toBeVisible();
});

test("holding the joystick moves the camera, letting go stops it", async ({ page }) => {
  await page.goto("/");
  await showControls(page);
  const stick = page.getByRole("group", { name: /Move the camera/ });
  const box = await stick.boundingBox();
  if (!box) throw new Error("no joystick");
  const cx = box.x + box.width / 2;
  const cy = box.y + box.height / 2;
  await page.mouse.move(cx, cy);
  await page.mouse.down();
  await page.mouse.move(cx - 45, cy, { steps: 4 });
  await page.waitForTimeout(1000);
  await page.mouse.up();
  await expect.poll(moves).toContain("stop");
  const got = moves();
  expect(got[0]).toBe("start left");
  expect(got).toContain("renew left");
});

test("settings: the camera, the theme, and the computer's own settings", async ({ page }) => {
  await page.goto("/settings");
  await expect(page.getByText("Nursery")).toBeVisible();
  await expect(page.getByRole("button", { name: "Change camera" })).toBeVisible();
  await page.getByRole("radio", { name: "Dark" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "night");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "night");
  await expect(page.getByRole("switch", { name: "Start HomeView when you log in to this computer" })).toBeVisible();
});

test("change camera opens setup with its four kinds of camera", async ({ page }) => {
  await page.goto("/settings");
  await page.getByRole("button", { name: "Change camera" }).click();
  await expect(page.getByRole("heading", { name: "Set up a camera", level: 2 })).toBeVisible();
  await expect(page.getByRole("button", { name: /Another brand/ })).toBeVisible();
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByRole("heading", { name: "Nursery" })).toBeVisible();
});
