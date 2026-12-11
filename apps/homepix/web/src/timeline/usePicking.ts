// SPDX-License-Identifier: AGPL-3.0-or-later
// Selecting in the timeline's grid (the multi-select design, the owner's choice A): a click opens the photo while
// nothing is selected; Ctrl-click (⌘ on a Mac) adds or removes one, Shift-click adds everything from the last one
// clicked (months not loaded yet are fetched first), and a mouse drag sweeps a box (useSweep, its tiles from the
// layout). On a phone a long press selects, with a buzz. Once anything is selected a plain click or tap adds or
// removes. A selected photo whose month comes back without it (deleted elsewhere) leaves the selection.
import { buzz } from "@home/design";
import type { MouseEvent, PointerEvent, RefObject } from "react";
import { useCallback, useEffect, useMemo, useRef } from "react";
import type { MonthItems, TimelineData } from "../api.ts";
import { type Box, useSweep } from "../useSweep.tsx";
import type { Row } from "./layout.ts";
import { type Picked, rangeOf, tilesInBox, useSelection } from "./selection.tsx";

const LONG_PRESS = 550; // ms, as the Declutter page's
const SLOP = 8; // px a finger may move before a long press is a scroll instead

type Args = {
  data: TimelineData;
  items: (month: string) => MonthItems | undefined;
  want: (months: string[]) => void;
  rows: Row[];
  cols: number;
  tile: number;
  gap: number;
  scroller: RefObject<HTMLDivElement | null>;
  onOpen?: (place: { id: number; month: string }) => void;
};

export function usePicking({ data, items, want, rows, cols, tile, gap, scroller, onOpen }: Args) {
  const { picked, set } = useSelection();
  const months = useMemo(() => data.months.map((m) => m.month), [data.months]);
  const anchor = useRef<number | null>(null);
  const pending = useRef<{ from: number; to: number } | null>(null);
  const press = useRef<{ id: number; timer: number; fired: boolean; x: number; y: number } | null>(null);
  const latest = useRef({ picked, items, months });
  latest.current = { picked, items, months };

  /** Where each loaded photo is: its month and the fingerprint it shows. */
  const where = useCallback((ids: Iterable<number>) => {
    const want = new Set(ids);
    const out: Picked = new Map();
    for (const m of latest.current.months) {
      const list = latest.current.items(m);
      if (!list) continue;
      list.ids.forEach((id, i) => {
        if (want.has(id)) out.set(id, { fingerprint: list.fingerprints[i]!, month: m });
      });
    }
    return out;
  }, []);

  const toggle = (id: number, month: string) => {
    const next = new Map(picked);
    if (next.has(id)) next.delete(id);
    else {
      const list = items(month);
      const fp = list?.fingerprints[list.ids.indexOf(id)];
      if (fp) next.set(id, { fingerprint: fp, month });
    }
    anchor.current = id;
    set(next);
  };

  const addRange = useCallback(
    (from: number, to: number) => {
      const r = rangeOf(latest.current.months, latest.current.items, from, to);
      if ("missing" in r) {
        pending.current = { from, to };
        want(r.missing);
        return;
      }
      pending.current = null;
      set(new Map([...latest.current.picked, ...where(r.ids)]));
    },
    [want, set, where],
  );

  // a Shift-click range waiting for months to arrive; and photos gone from months that came back
  useEffect(() => {
    if (pending.current) addRange(pending.current.from, pending.current.to);
    let gone = false;
    for (const [id, p] of picked) {
      const list = items(p.month);
      if (list && !list.ids.includes(id)) gone = true;
    }
    if (gone) set(new Map([...picked].filter(([id, p]) => items(p.month)?.ids.includes(id) ?? true)));
  });

  const click = (e: MouseEvent, id: number, month: string) => {
    const p = press.current;
    if (p?.fired && p.id === id) {
      press.current = null;
      return; // (the long press that selected it)
    }
    if (e.shiftKey && anchor.current !== null) {
      const from = anchor.current;
      anchor.current = id;
      return addRange(from, id);
    }
    if (e.shiftKey || e.ctrlKey || e.metaKey || picked.size > 0) return toggle(id, month);
    onOpen?.({ id, month });
  };

  const cancelPress = () => {
    if (press.current && !press.current.fired) {
      window.clearTimeout(press.current.timer);
      press.current = null;
    }
  };
  const touch = {
    down: (e: PointerEvent, id: number, month: string) => {
      cancelPress();
      if (e.pointerType !== "touch") return;
      const p = { id, timer: 0, fired: false, x: e.clientX, y: e.clientY };
      p.timer = window.setTimeout(() => {
        p.fired = true;
        buzz();
        const { picked } = latest.current;
        if (!picked.has(id)) {
          anchor.current = id;
          set(new Map([...picked, ...where([id])]));
        }
      }, LONG_PRESS);
      press.current = p;
      void month;
    },
    move: (e: PointerEvent) => {
      const p = press.current;
      if (p && !p.fired && Math.hypot(e.clientX - p.x, e.clientY - p.y) > SLOP) cancelPress();
    },
    up: () => {
      if (press.current && !press.current.fired) cancelPress();
    },
    cancel: cancelPress,
    menu: (e: MouseEvent) => {
      if (press.current) e.preventDefault(); // (a finger held on a tile: no "save image" menu)
    },
  };

  // the mouse's box: useSweep with the tiles from the layout
  const ticked = useMemo(() => new Set(picked.keys()), [picked]);
  const tilesIn = useCallback(
    (box: Box) => tilesInBox(rows, cols, tile, gap, latest.current.items, box),
    [rows, cols, tile, gap],
  );
  const sweep = useSweep(
    [],
    ticked,
    (next) => {
      const now = latest.current.picked;
      const kept: Picked = new Map([...now].filter(([id]) => next.has(id)));
      const added = where([...next].filter((id) => !now.has(id)));
      set(new Map([...kept, ...added]));
    },
    scroller,
    tilesIn,
  );

  return { picked, selecting: picked.size > 0, click, touch, sweep };
}
