// SPDX-License-Identifier: AGPL-3.0-or-later
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "@playwright/test";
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

test("the viewer: the camera's name, sound off with its button, Full, and the joystick", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Nursery" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Sound off — tap for sound" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Full" })).toBeVisible();
  await expect(page.getByRole("group", { name: /Move the camera/ })).toBeVisible();
});

test("holding the joystick moves the camera, letting go stops it", async ({ page }) => {
  await page.goto("/");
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

test("settings: the camera, day and night, and the computer's own settings", async ({ page }) => {
  await page.goto("/settings");
  await expect(page.getByText("Nursery")).toBeVisible();
  await expect(page.getByRole("button", { name: "Change camera" })).toBeVisible();
  await page.getByRole("radio", { name: "Night" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "night");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "night");
  await expect(page.getByRole("switch", { name: "Start with this computer" })).toBeVisible();
});

test("change camera opens setup with its four kinds of camera", async ({ page }) => {
  await page.goto("/settings");
  await page.getByRole("button", { name: "Change camera" }).click();
  await expect(page.getByRole("heading", { name: "Set up a camera", level: 2 })).toBeVisible();
  await expect(page.getByRole("button", { name: /Another brand/ })).toBeVisible();
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByRole("heading", { name: "Nursery" })).toBeVisible();
});
