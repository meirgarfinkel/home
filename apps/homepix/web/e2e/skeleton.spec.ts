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

test("on this computer ☰ has Start with this computer and Quit HomePix (asked first)", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Menu" }).click();
  const starts = page.getByRole("menuitem", { name: "Start with this computer" });
  await expect(starts).toHaveAccessibleDescription("Off");
  await starts.click();
  await page.getByRole("button", { name: "Menu" }).click();
  await expect(page.getByRole("menuitem", { name: "Start with this computer" })).toHaveAccessibleDescription("On");
  await page.getByRole("menuitem", { name: "Start with this computer" }).click(); // (back off for the other tests)
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("menuitem", { name: "Quit HomePix" }).click();
  const dialog = page.getByRole("dialog", { name: "Quit HomePix?" });
  await expect(dialog.getByText("Phones can't reach HomePix until it's started again on this computer.")).toBeVisible();
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await expect(dialog).toBeHidden();
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("menuitem", { name: "Quit HomePix" }).click();
  await page.getByRole("dialog", { name: "Quit HomePix?" }).getByRole("button", { name: "Quit" }).click();
  await expect(page.getByText("HomePix has stopped.")).toBeVisible();
  await expect(page.getByText("Start it again from the applications menu.")).toBeVisible();
});
