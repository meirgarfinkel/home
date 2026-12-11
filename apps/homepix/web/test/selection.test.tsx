// SPDX-License-Identifier: AGPL-3.0-or-later
import { act, renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import type { MonthItems } from "../src/api.ts";
import { rows } from "../src/timeline/layout.ts";
import { rangeOf, SelectionProvider, tilesInBox, useSelection } from "../src/timeline/selection.tsx";

const month = (ids: number[]): MonthItems => ({
  ids,
  kinds: "p".repeat(ids.length),
  durations: {},
  fingerprints: ids.map((i) => String(i).padStart(40, "0")),
});
const lists: Record<string, MonthItems> = { "2026-03": month([1, 2, 3, 4, 5]), "2026-02": month([6, 7]) };
const items = (m: string) => lists[m];

// 3 across, tiles 100 px, gaps 3, headings 52: Mar's heading 0-52, rows at 52 and 155; Feb's heading at 258
const laid = rows(
  [
    { month: "2026-03", count: 5 },
    { month: "2026-02", count: 2 },
  ],
  3,
  100,
  3,
  52,
);

test("a box touches the loaded tiles under it, across a month heading", () => {
  // from the middle of Mar's second row (tiles 4, 5) down into Feb's row (6, 7), the first two columns
  expect(tilesInBox(laid, 3, 100, 3, items, { left: 10, top: 180, width: 120, height: 150 })).toEqual([4, 5, 6, 7]);
  expect(tilesInBox(laid, 3, 100, 3, items, { left: 210, top: 60, width: 20, height: 20 })).toEqual([3]);
  expect(tilesInBox(laid, 3, 100, 3, items, { left: 0, top: 0, width: 300, height: 40 })).toEqual([]); // a heading
});

test("a range in timeline order, within a month and across months", () => {
  const months = ["2026-03", "2026-02"];
  expect(rangeOf(months, items, 2, 4)).toEqual({ ids: [2, 3, 4] });
  expect(rangeOf(months, items, 7, 4)).toEqual({ ids: [4, 5, 6, 7] });
});

test("a range over a month not loaded yet says which to fetch", () => {
  const months = ["2026-03", "2026-01", "2026-02"];
  expect(rangeOf(months, items, 2, 6)).toEqual({ missing: ["2026-01"] });
});

test("the selection: set, then clear", () => {
  const wrapper = ({ children }: { children: ReactNode }) => <SelectionProvider>{children}</SelectionProvider>;
  const { result } = renderHook(() => useSelection(), { wrapper });
  expect(result.current.picked.size).toBe(0);
  act(() => result.current.set(new Map([[1, { fingerprint: "a", month: "2026-03" }]])));
  expect([...result.current.picked.keys()]).toEqual([1]);
  act(() => result.current.clear());
  expect(result.current.picked.size).toBe(0);
});
