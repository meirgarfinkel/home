// SPDX-License-Identifier: AGPL-3.0-or-later
import { defaultCols, monthAt, offsetOf, revealOffset, rows, STEPS, tileSize } from "../src/timeline/layout.ts";

const months = [
  { month: "2026-03", count: 23 },
  { month: "2026-01", count: 1 },
  { month: "2025-12", count: 10_000 },
];

test("row tops are running totals of their heights", () => {
  const r = rows(months, 5, 100, 3, 44);
  let top = 0;
  for (const row of r) {
    expect(row.top).toBe(top);
    top += row.height;
  }
});

test("a month is its heading then ceil(count / cols) tile rows", () => {
  const r = rows(months, 5, 100, 3, 44);
  const march = r.filter((x) => x.month === "2026-03");
  expect(march[0]!.kind).toBe("head");
  expect(march.filter((x) => x.kind === "tiles")).toHaveLength(5);
  const last = march.at(-1)!;
  expect(last.kind === "tiles" && [last.first, last.count]).toEqual([20, 3]);
  expect(r.filter((x) => x.month === "2025-12" && x.kind === "tiles")).toHaveLength(2000);
});

test("every month's offset finds that month again", () => {
  for (const cols of STEPS) {
    const r = rows(months, cols, tileSize(1000, cols, 3), 3, 44);
    for (const m of months) expect(monthAt(r, offsetOf(r, m.month))).toBe(m.month);
  }
});

test("an offset partway through a month is that month", () => {
  const r = rows(months, 5, 100, 3, 44);
  expect(monthAt(r, offsetOf(r, "2026-01") - 1)).toBe("2026-03");
  expect(monthAt(r, 10_000_000)).toBe("2025-12");
  expect(monthAt(r, -5)).toBe("2026-03");
});

test("tiles fill the width with gaps between", () => {
  expect(tileSize(1003, 5, 3)).toBeCloseTo(198.2);
});

test("the default is 5 across on a wide window and 3 on a narrow one", () => {
  expect(STEPS).toEqual([9, 7, 5, 4, 3, 2]);
  expect(defaultCols(1280)).toBe(5);
  expect(defaultCols(390)).toBe(3);
});

test("a place inside a month is kept when the size changes", async () => {
  const { anchorAt, offsetFor } = await import("../src/timeline/layout.ts");
  const big = [
    { month: "2026-03", count: 10_000 },
    { month: "2026-02", count: 50 },
  ];
  const five = rows(big, 5, 100, 3, 52);
  const placeAt = offsetOf(five, "2026-03") + 52 + 1000 * 103; // row 1,000 of 2,000 in March
  const anchor = anchorAt(five, placeAt);
  expect(anchor.month).toBe("2026-03");
  const three = rows(big, 3, 160, 3, 52);
  const back = offsetFor(three, anchor);
  expect(anchorAt(three, back).month).toBe("2026-03");
  const marchRows = Math.ceil(10_000 / 3);
  const rowNow = Math.round((back - 52) / 163);
  expect(Math.abs(rowNow - marchRows / 2)).toBeLessThan(3); // about halfway through March, as before
});

test("closing the viewer shows the last photo seen, moving the timeline as little as possible", () => {
  const months = [
    { month: "2026-03", count: 30 },
    { month: "2026-02", count: 30 },
  ];
  const r = rows(months, 3, 100, 3, 52); // rows of 3 tiles, 103 px each; a 52 px heading per month
  const rowOf = (month: string, i: number) =>
    r.find((x) => x.kind === "tiles" && x.month === month && x.first <= i && i < x.first + x.count)!;
  // already on screen: stays where it is
  expect(revealOffset(r, "2026-03", 4, 0, 600)).toBeNull();
  // below the screen: scrolled just enough for its row to show at the bottom
  const below = rowOf("2026-02", 25);
  expect(revealOffset(r, "2026-02", 25, 0, 600)).toBe(below.top + below.height - 600);
  // above the screen: its row at the top
  const above = rowOf("2026-03", 0);
  expect(revealOffset(r, "2026-03", 0, 2000, 600)).toBe(above.top);
  // an unknown place: nothing to do
  expect(revealOffset(r, "2025-01", 0, 0, 600)).toBeNull();
});
