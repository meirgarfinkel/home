// SPDX-License-Identifier: AGPL-3.0-or-later
import { connect } from "node:net";
import { networkInterfaces } from "node:os";
import { expect, test } from "@playwright/test";

const PORT = 47290;

test("the computer's owner starts at the timeline, with Add folder", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Your photos will appear here" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Add folder" })).toBeVisible();
});

test("Use on your phone offers to sign in with Tailscale", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Use on your phone" }).click();
  await expect(page).toHaveURL(/\/phone$/);
  await expect(page.getByRole("button", { name: "Sign in with Tailscale" })).toBeVisible();
  await page.getByRole("button", { name: "Back" }).click();
  await expect(page.getByRole("button", { name: "Add folder" })).toBeVisible();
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
