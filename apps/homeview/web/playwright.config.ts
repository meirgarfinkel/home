// SPDX-License-Identifier: AGPL-3.0-or-later
// homeview's page in a real browser, served by the real server with a fake go2rtc and a throwaway data folder
// (serve_for_e2e.py): one camera that moves, already set up.
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig, devices } from "@playwright/test";

export const PORT = 47272;
// (set once, in the runner: its workers load this file again and must find the same folder)
process.env.HOMEVIEW_E2E_DATA ??= mkdtempSync(join(tmpdir(), "homeview-e2e-"));
export const DATA = process.env.HOMEVIEW_E2E_DATA;

export default defineConfig({
  reporter: [["list"]],
  testDir: "e2e",
  workers: 1,
  use: { baseURL: `http://localhost:${PORT}` },
  // (a phone, and Firefox on a computer: the owner's browser)
  projects: [
    { name: "phone", use: { ...devices["Pixel 7"] } },
    { name: "firefox", use: { ...devices["Desktop Firefox"] } },
  ],
  webServer: {
    command: "cd ../../.. && uv run python apps/homeview/server/tests/serve_for_e2e.py",
    url: `http://localhost:${PORT}/api/status`,
    reuseExistingServer: false,
    env: { HOME_DATA_DIR: DATA, HOMEVIEW_E2E_PORT: String(PORT), HOMEVIEW_E2E_CAMERA: "1" },
    timeout: 60_000,
  },
});
