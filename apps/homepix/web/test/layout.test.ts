// SPDX-License-Identifier: AGPL-3.0-or-later
import { defaultCols, monthAt, offsetOf, rows, STEPS, tileSize } from "../src/timeline/layout.ts";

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
