// SPDX-License-Identifier: AGPL-3.0-or-later
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, test } from "@playwright/test";
import { INFO } from "../playwright.config.ts";

const ORIGIN = { Origin: "http://localhost:47290" };

test("an import shows in Settings with its folders and its line", async ({ page, request }) => {
  const { library } = JSON.parse(readFileSync(INFO, "utf8")) as { library: string };
  const comesFrom = mkdtempSync(join(tmpdir(), "homepix-e2e-inbox-")); // empty: nothing is ever imported
  const made = await request.post("/api/imports", {
    headers: ORIGIN,
    data: { name: "Test inbox", comesFrom, goesInto: library, tidy: false, emptyAfter: true, askFirst: false },
  });
  const { id } = (await made.json()) as { id: number };
  try {
    await page.goto("/settings");
    await expect(page.getByRole("heading", { name: "Imports" })).toBeVisible();
    await expect(page.getByText("Test inbox")).toBeVisible();
    await expect(page.getByText(`${comesFrom} → Pictures`)).toBeVisible();
    await expect(page.getByText(/^(Checked \d\d:\d\d|Not checked yet)$/)).toBeVisible();
    await page.getByRole("button", { name: "Edit" }).click();
    await expect(page.getByRole("dialog", { name: "Change import automation" })).toBeVisible();
    await page.getByRole("button", { name: "Cancel" }).click();
  } finally {
    await request.delete(`/api/imports/${id}`, { headers: ORIGIN });
    rmSync(comesFrom, { recursive: true, force: true });
  }
});
