// SPDX-License-Identifier: AGPL-3.0-or-later
import { connect } from "node:net";
import { networkInterfaces } from "node:os";
import { expect, test } from "@playwright/test";

const PORT = 47290;

test("the computer's owner starts at the timeline, with Settings in the menu", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 2 }).first()).toBeVisible();
  await page.getByRole("button", { name: "Menu" }).click();
  await expect(page.getByRole("menuitem", { name: "Settings" })).toBeVisible();
});

test("Use on your phone offers to sign in with Tailscale", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("menuitem", { name: "Use on your phone" }).click();
  await expect(page).toHaveURL(/\/phone$/);
  await expect(page.getByRole("button", { name: "Sign in with Tailscale" })).toBeVisible();
  await page.getByRole("button", { name: "HomePix" }).click();
  await expect(page.getByRole("heading", { level: 2 }).first()).toBeVisible();
});

test("opening /phone directly works", async ({ page }) => {
  await page.goto("/phone");
  await expect(page.getByRole("button", { name: "Sign in with Tailscale" })).toBeVisible();
});

function lanAddress(): string | undefined {
  for (const list of Object.values(networkInterfaces())) {
    for (const a of list ?? []) if (a.family === "IPv4" && !a.internal) return a.address;
  }
  return undefined;
}

test("another computer on the network can't reach it", async () => {
  const ip = lanAddress();
  test.skip(!ip, "this machine has no network address");
  const reached = await new Promise<boolean>((done) => {
    const socket = connect({ host: ip!, port: PORT, timeout: 2000 });
    socket.on("connect", () => {
      socket.destroy();
      done(true);
    });
    socket.on("error", () => done(false));
    socket.on("timeout", () => {
      socket.destroy();
      done(false);
    });
  });
  expect(reached).toBe(false);
});

test("the bar is as wide as the Use on your phone card on every page, the library too", async ({ page }) => {
  await page.setViewportSize({ width: 1500, height: 900 });
  const across = async (selector: string) => {
    const box = await page.locator(selector).first().boundingBox();
    return { x: box?.x, width: box?.width };
  };
  await page.goto("/phone");
  const card = await across(".ds-card");
  expect(card.width).toBe(832);
  expect(await across(".ds-bar")).toEqual(card);
  await page.goto("/settings");
  expect(await across(".ds-card")).toEqual(card);
  expect(await across(".ds-bar")).toEqual(card);
  await page.goto("/");
  await expect(page.locator(".hp-grid")).toBeVisible();
  expect(await across(".ds-bar")).toEqual(card);
});
