// SPDX-License-Identifier: AGPL-3.0-or-later
// homepix's page in a real browser, served by the real server with a fake Tailscale helper.
import { defineConfig, devices } from "@playwright/test";

const PORT = 47290;

export default defineConfig({
  testDir: "e2e",
  reporter: [["list"]],
  use: { baseURL: `http://localhost:${PORT}` },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command: "pnpm build && cd ../../.. && uv run python apps/homepix/server/tests/serve_for_e2e.py",
    url: `http://localhost:${PORT}/api/health`,
    reuseExistingServer: false,
    timeout: 120_000,
    env: { E2E_PORT: String(PORT) },
  },
});
