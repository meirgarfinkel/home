// SPDX-License-Identifier: AGPL-3.0-or-later
// Renders public/homeview-icon.svg into the server's homeview-icon.png (512 px, transparent corners), the tray's
// and the downloads' icon: node tools/icon-png.mjs, from apps/homeview/web.
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const here = dirname(fileURLToPath(import.meta.url));
const svg = readFileSync(join(here, "../public/homeview-icon.svg"), "utf8");
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 512, height: 512 } });
await page.setContent(`<html><body style="margin:0;background:transparent">${svg}</body></html>`);
await page.locator("svg").screenshot({
  path: join(here, "../../server/homeview_server/homeview-icon.png"),
  omitBackground: true,
});
await browser.close();
