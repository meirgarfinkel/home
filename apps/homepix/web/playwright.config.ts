// SPDX-License-Identifier: AGPL-3.0-or-later
// homepix's page in a real browser, served by the real server with a fake Tailscale helper: a small synthetic
// library for behaviour ("e2e"), and 250,000 photos for speed ("speed", ADR 0008).
import { tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig, devices } from "@playwright/test";

export const SMALL = 47290;
export const SPEED = 47292;
export const INFO = join(tmpdir(), "homepix-e2e-info.json");
const serve = "cd ../../.. && uv run python apps/homepix/server/tests/serve_for_e2e.py";
// E2E_SKIP_BUILD=1 uses the page as it's built already (say, by a running `vite build --watch`, which a second
// build would collide with).
const build = process.env.E2E_SKIP_BUILD ? "" : "pnpm build && ";

export default defineConfig({
  reporter: [["list"]],
  // The test runner itself crashes now and then on this machine (SIGSEGV in a Node worker, any test): fewer
  // workers and one retry keep that from failing a run. A retried test is reported as "flaky" in the output.
  workers: 2,
  retries: 1,
  projects: [
    {
      name: "e2e",
      testDir: "e2e",
      testIgnore: /(speed|changes)\.spec\.ts/,
      use: { ...devices["Desktop Chrome"], baseURL: `http://localhost:${SMALL}` },
    },
    {
      // changes the library (Delete, Undo): after the others, which count what's in it
      name: "changes",
      testDir: "e2e",
      testMatch: /\/changes\.spec\.ts/,
      dependencies: ["e2e"],
      use: { ...devices["Desktop Chrome"], baseURL: `http://localhost:${SMALL}` },
    },
    {
      // changes faces, with Undo too: after Delete's test, so neither Undo takes back the other's change
      name: "faces-changes",
      testDir: "e2e",
      testMatch: /viewer-faces-changes\.spec\.ts/,
      dependencies: ["changes"],
      use: { ...devices["Desktop Chrome"], baseURL: `http://localhost:${SMALL}` },
    },
    {
      // Move all and its Undo: after the faces test, so neither Undo takes back the other's change
      name: "dups-changes",
      testDir: "e2e",
      testMatch: /duplicates-changes\.spec\.ts/,
      dependencies: ["faces-changes"],
      use: { ...devices["Desktop Chrome"], baseURL: `http://localhost:${SMALL}` },
    },
    {
      // Keep, Move to Trash and their Undo: after Move all's, so no Undo takes back another test's change
      name: "declutter-changes",
      testDir: "e2e",
      testMatch: /declutter-changes\.spec\.ts/,
      dependencies: ["dups-changes"],
      use: { ...devices["Desktop Chrome"], baseURL: `http://localhost:${SMALL}` },
    },
    {
      // Rotate, Organize library and their Undo: after Declutter's, so no Undo takes back another test's change
      name: "organize-changes",
      testDir: "e2e",
      testMatch: /organize-changes\.spec\.ts/,
      dependencies: ["declutter-changes"],
      use: { ...devices["Desktop Chrome"], baseURL: `http://localhost:${SMALL}` },
    },
    {
      // selecting, Delete and its Undo: after Organize's, so no Undo takes back another test's change
      name: "select-changes",
      testDir: "e2e",
      testMatch: /select-changes\.spec\.ts/,
      dependencies: ["organize-changes"],
      use: { ...devices["Desktop Chrome"], baseURL: `http://localhost:${SMALL}` },
    },
    {
      name: "speed",
      testDir: "e2e",
      testMatch: /speed\.spec\.ts/,
      fullyParallel: false,
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 1280, height: 800 },
        baseURL: `http://localhost:${SPEED}`,
      },
    },
  ],
  webServer: [
    {
      command: `${build}${serve}`,
      url: `http://localhost:${SMALL}/api/health`,
      reuseExistingServer: false,
      timeout: 180_000,
      env: { E2E_PORT: String(SMALL), E2E_MODE: "small", E2E_INFO: INFO },
    },
    {
      command: serve,
      url: `http://localhost:${SPEED}/api/health`,
      reuseExistingServer: false,
      timeout: 300_000,
      env: { E2E_PORT: String(SPEED), E2E_MODE: "250k" },
    },
  ],
});
