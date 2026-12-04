// SPDX-License-Identifier: AGPL-3.0-or-later
// The page itself never zooms (the owner, on the iPhone: "the top bar grows in size and the library as well");
// the grid's pinch and the viewer's zoom are the page's own.
import { readFileSync } from "node:fs";
import { stopPageZoom } from "../src/pageZoom.ts";

test("the page says it can't be zoomed", () => {
  const html = readFileSync(`${process.cwd()}/index.html`, "utf8");
  const viewport = html.match(/name="viewport" content="([^"]+)"/)?.[1] ?? "";
  expect(viewport).toContain("maximum-scale=1");
  expect(viewport).toContain("user-scalable=no");
});

test("an iPhone's pinch on the page doesn't zoom it", () => {
  stopPageZoom(document);
  for (const type of ["gesturestart", "gesturechange"]) {
    const e = new Event(type, { cancelable: true });
    document.dispatchEvent(e);
    expect(e.defaultPrevented).toBe(true);
  }
});
