// SPDX-License-Identifier: AGPL-3.0-or-later
// homedocs' page in a real browser, served by the real server with a throwaway data folder (serve_for_e2e.py).
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig, devices } from "@playwright/test";

export const PORT = 47262;
const data = mkdtempSync(join(tmpdir(), "homedocs-e2e-"));

export default defineConfig({
  reporter: [["list"]],
  testDir: "e2e",
  workers: 1,
  use: { ...devices["Pixel 7"], baseURL: `http://localhost:${PORT}` },
  webServer: {
    command: "cd ../../.. && uv run python apps/homedocs/server/tests/serve_for_e2e.py",
    url: `http://localhost:${PORT}/api/status`,
    reuseExistingServer: false,
    env: { HOME_DATA_DIR: data, HOMEDOCS_E2E_PORT: String(PORT) },
    timeout: 60_000,
  },
});
