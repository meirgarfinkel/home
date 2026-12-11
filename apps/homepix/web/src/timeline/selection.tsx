// SPDX-License-Identifier: AGPL-3.0-or-later
// The photos selected in the timeline's grid (the multi-select design): each id with the fingerprint it showed,
// so an action never touches a photo that has since become another. Held above the page, so the top bar can show
// the selection bar in its place. And the grid's arithmetic for selecting: which tiles a dragged box touches
// (from the layout, never from what's drawn: rows off screen don't exist), and a Shift-click range.
import { createContext, type ReactNode, useCallback, useContext, useMemo, useState } from "react";
import type { MonthItems } from "../api.ts";
import type { Box } from "../useSweep.tsx";
import type { Row } from "./layout.ts";

/** id → the fingerprint it showed, and its month (to drop it once that month comes back without it). */
export type Picked = Map<number, { fingerprint: string; month: string }>;

type Items = (month: string) => MonthItems | undefined;

/** The loaded tiles a box (in the grid's scrolled coordinates) touches, in timeline order. */
export function tilesInBox(rows: Row[], cols: number, tile: number, gap: number, items: Items, box: Box): number[] {
  const out: number[] = [];
  const bottom = box.top + box.height;
  const right = box.left + box.width;
  for (const row of rows) {
    if (row.top >= bottom) break;
    if (row.kind !== "tiles" || row.top + tile <= box.top) continue;
    const ids = items(row.month)?.ids;
    if (!ids) continue;
    for (let c = 0; c < Math.min(row.count, cols); c++) {
      const x = c * (tile + gap);
      if (x < right && box.left < x + tile) {
        const id = ids[row.first + c];
        if (id !== undefined) out.push(id);
      }
    }
  }
  return out;
}

/** The photos from one to another (either way round), in timeline order; or the months between them that
 * aren't loaded yet, to fetch first. */
export function rangeOf(
  months: string[],
  items: Items,
  from: number,
  to: number,
): { ids: number[] } | { missing: string[] } {
  const monthOf = (id: number) => months.findIndex((m) => items(m)?.ids.includes(id));
  let a = monthOf(from);
  let b = monthOf(to);
  if (a < 0 || b < 0) return { ids: [to] };
  if (a > b || (a === b && items(months[a]!)!.ids.indexOf(from) > items(months[a]!)!.ids.indexOf(to)))
    [a, b, from, to] = [b, a, to, from];
  const missing = months.slice(a, b + 1).filter((m) => !items(m));
  if (missing.length) return { missing };
  const ids: number[] = [];
  for (let m = a; m <= b; m++) {
    const list = items(months[m]!)!.ids;
    const start = m === a ? list.indexOf(from) : 0;
    const end = m === b ? list.indexOf(to) : list.length - 1;
    ids.push(...list.slice(start, end + 1));
  }
  return { ids };
}

type Selection = { picked: Picked; set: (next: Picked) => void; clear: () => void };
const NONE: Picked = new Map();
const Context = createContext<Selection>({ picked: NONE, set: () => {}, clear: () => {} });

export function SelectionProvider({ children }: { children: ReactNode }) {
  const [picked, setPicked] = useState<Picked>(NONE);
  const clear = useCallback(() => setPicked(NONE), []);
  const value = useMemo(() => ({ picked, set: setPicked, clear }), [picked, clear]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export const useSelection = () => useContext(Context);
