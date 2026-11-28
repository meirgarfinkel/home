// SPDX-License-Identifier: Apache-2.0
// Screenshot and behaviour tests against the built style page, on its own port (4327) so a running dev
// server on 4317 is never mistaken for it.
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  reporter: [["list"]],
  expect: { toHaveScreenshot: { animations: "disabled", maxDiffPixelRatio: 0.002 } },
  use: { baseURL: "http://localhost:4327" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 900 } } }],
  webServer: {
    command: "pnpm build:page && pnpm preview --port 4327",
    url: "http://localhost:4327",
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },
});
